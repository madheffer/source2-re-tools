# Performance rules (web/)

How the editor stays at frame rate on real maps. Read this before writing anything that runs per
mouse move, per frame or per drag tick. The rules come from a profile, not taste: the first gizmo drag
on a base CS2 map (`csgo/maps/editor/zoo/cache_zoo.vmap`: 1 560 nodes, 377 meshes, 16 572 faces)
stalled the main thread for about 700 ms on every mouse move, which froze the editor. Every rule below
is one of the causes found there.

## The rule behind the rules: work proportional to what changed

A drag moves one node. Something that costs O(map) per mouse move is a bug, however fast it is on the
18-node sample map. Hammer is built the same way: CObjectSelectionSet snapshots the selection once at
the start of a transform (vf57 `0x180933760`), applies each tick to the selected nodes only (vf58
`0x1809336d0`), and finishes once (vf62). When Valve's structure for an operation is known, copy it;
it is usually the efficient shape as well as the correct one ([do as Valve does](REVERSING.md)).

## Document edits

- **Never mutate a node.** Return a new object for a node that changes; leave every other node as the
  same object. Object identity is the cache key for everything downstream (React memo, geometry,
  `WeakMap` caches). One stray mutation means a stale view; one stray copy means a full rebuild.
- **Hot paths use `editNodes(desc, ids, fn, chain)`**, which replaces only the nodes in `ids`. `edit()`
  deep-copies the whole document (`cloneNodes`) and gives every node a new identity, so every view
  of every node rebuilds. It is fine for a menu command, never for a drag, stroke or slider.
- **One undo group per gesture.** Give every write of one drag the same chain id
  (`drag:<id>:<serial>`). The document is snapshotted once, when the group starts, never per tick.
- **Return early when nothing changed.** Pointer events fire far more often than the snapped value
  changes; compare before writing (see `Gizmo.tsx`).

## Store subscriptions

- **Never `useHammer()` without a selector.** It re-renders on every store change, including the fps
  counter, the cursor text and hover, which change on every mouse move.
- **Select the smallest value that drives the render**: a primitive (`s.selection.length`), or a
  derived list wrapped in `useShallow` so it only re-renders when the result changes.
- **Panels that show the document select row data, not `s.nodes`.** The outliner selects one string
  per node (id, kind, hidden, label), VisGroups one per group, the asset pane the referenced paths.
  Moving a node changes none of those, so none of them re-render during a drag.
- **Selectors run on every store change, in every mounted component.** Keep them to one cheap pass at
  most. Per-node derived data that is expensive (material references, bounds) is cached in a
  `WeakMap` keyed by the node part it comes from (`assets/map-references.ts`).

## Views of map nodes

- **Node components are memoized** (`NodeObject`), and their props are per node: pass `hover` only to
  the node it names, not to all of them.
- **Long lists reuse their elements** (`features/viewport/element-cache.ts`): an unchanged node gets
  the identical React element back, so React skips it without even comparing props. A list of 10 000
  nodes then costs one element after a move, not 10 000.
- **No per-node scans of the whole map.** `nodes.some(...)` inside a component rendered once per node
  is O(N²) per store change. Compute it once in the parent and pass it down (`unlitMap` in `Scene`).
- **GPU buffers rebuild only when their source object changes.** Geometry `useMemo`s depend on the
  mesh object, not on derived arrays, and are disposed in an effect. A move changes the node's
  group transform, not its vertex buffers.

## Extra render passes

- **Never `gl.render(scene)` for a pass that draws a few objects.** Every call walks the whole scene
  graph and recomputes every world matrix (`updateMatrixWorld`, `projectObject`), even when only the
  selection is visible. Draw the few objects through a proxy `Scene` that borrows them as its child
  list (no reparenting) with `matrixWorldAutoUpdate = false`; their matrices are this frame's already
  (`selection-outline.ts`).
- **Reuse what the view pass already made.** Hammer writes the selection outline into the view's own
  stencil, tested against the view's depth; a second depth pass over the scene to recreate that depth
  doubles the draw calls. The canvas has a stencil buffer (`gl={{ stencil: true }}`) for this.

## Matrices

- **Map nodes are static for the renderer.** Each node's objects sit under a `StaticNode` group:
  matrixAutoUpdate is off, and their matrices are composed when the node renders or gains a child.
  The view's scene has matrixWorldAutoUpdate off, and `updateViewMatrices` updates only the scene's
  other children (grid, lights, gizmo) before each render (`viewport/static-matrices.ts`).
- In three r187 `matrixWorldAutoUpdate = false` on a child does not stop the walk: `updateMatrixWorld`
  still visits and recomposes every descendant. Skipping work means matrixAutoUpdate off on the
  objects themselves, or not walking them at all.
- **Anything that moves a node's objects goes through the node's props** (an `editNodes` write), never
  `object.position.set` on a map object: nothing would recompose its matrix. Gizmos move their own
  proxy object, which is outside the nodes.
- Find a node's objects through `nodeGroups(scene, ids)`, not `scene.traverse`.
- **Whole nodes are culled first.** A node's world bounding sphere is measured when its matrices are
  composed; before each render `cullNodes` hides the nodes outside the frustum for that render only,
  so three.js never walks or tests their objects. A node with something that must always draw
  (`frustumCulled` off, as a model warming its materials; sprites, instanced and skinned meshes) is
  never culled, and is measured again each render until it no longer must.

## Draw calls

- **Draw by material, not by object.** Every draw costs three.js ~9 µs of CPU (program, uniforms,
  state), so a view of a big map is bound by how many there are. World mesh parts go into one
  `BatchedMesh` per material and shading (`viewport/mesh-batches.ts`), entity helper boxes into one
  batch for their shapes and one `LineSegments` for their outlines (`viewport/helper-batches.ts`).
  A node registers its parts in a layout effect and removes them on unmount; a part is replaced in
  place while it fits its reserved vertices (`part-batch.ts`).
- **A node's own objects stay for interaction**, on the pick layer (`pick-layer.ts`): the camera
  does not draw them, the view's raycaster (all layers) picks them, and the selection outline draws
  them into its stencil. They share one material instead of making one per part.
- **Model helpers batch by look** (`models/model-batches.ts`): a part's material is fully given by
  shading, colour texture, look plan and entity tint, so parts with the same look share one material
  and one draw across models. A part geometry is uploaded once per model, body-group mask and draw;
  every placement is an instance of it, so a prop placed 200 times costs the draws of one. Parts that
  use the CS2 programs (with their warm-up draw) and wire views still draw per part.
- **BatchedMesh needs two fixes in three r187** (`part-batch.ts`): it measures its bounds once and
  never again (three.js culls the whole batch by them), so every add, move or geometry change clears
  them; and it re-culls, re-sorts and re-uploads its draw list on every render, so it reuses the last
  one while the camera and the batch are unchanged (`reuseDrawLists`).
- A new kind of map object that appears many times draws through a batch too, not one mesh per node.
- Selected helpers draw their own wider outline; batch only what is identical across nodes.

## Per-frame material changes

The view renders every frame, so anything that marks a material changed every frame makes three.js
rebuild that material's program parameters every frame (`getParameters`, `getProgram`).

- **No transparent double-sided material without `forceSinglePass`.** three.js draws those in two
  passes (back faces, then front) and sets `material.needsUpdate` before each. Gizmo handles, the
  grid, face overlays, sprite quads and CS2 materials with F_RENDER_BACKFACES (which Source 2 draws
  in one pass, culling off) are single-pass; `singlePass(root)` does it for a third-party object
  (`viewport/single-pass.ts`).
- **Third-party per-frame updates run only on change.** three-stdlib's TransformControls re-poses and
  re-tints every handle each frame; `idleWhenStill` skips it while the camera, the attached object,
  the hovered axis, the drag state and the settings are unchanged (`viewport/gizmo-idle.ts`).
- **No allocation in `useFrame`.** Keep scratch vectors and quaternions in a `useMemo` (`RotateGizmo`).
- To find a material that changes every frame: trap `material.version` with a setter and log the
  stack (it names three's two-pass path, a setter such as `alphaTest`, or the caller).

## Transient, high-frequency state

Cursor text, fps, hover and drag previews change many times per second. Components that render many
children should not read them; read them in the small component that displays them, or keep them in
a module variable or ref (as `manipulatorHover` and `useTransforming` do) when nothing needs to render.

## Checklist for a change that runs per frame or per move

1. What does one tick cost on `cache_zoo.vmap`? If it grows with the map, fix the structure first.
2. Does it write the document with `editNodes` and a chain id, and skip writes that change nothing?
3. Does every component it touches subscribe with a selector that ignores the parts that changed?
4. Does any node outside the change get a new identity?
5. How does Hammer structure the same operation (begin / update / end, what is snapshotted)? Check
   the decompile before inventing a structure.

## Measuring

- Use headless Edge against the dev server, not your own browser (its extensions and other tabs skew
  the numbers), and a real base CS2 map, not the sample map: load a `.vmap` and append its nodes, or
  open it through File > Open.
- Record a CPU profile over the gesture (CDP `Profiler.start` / `stop`, or the Performance panel) and
  read the totals per source file; watch `longtask` entries (any task over 50 ms is a dropped frame).
- Numbers from the dev server include React's development overhead; compare before and after on the
  same build.

Baseline after the drag fix (dev server, headless Edge, cache_zoo nodes added to the sample map,
2 views, 120 drag ticks of the floor along X):

| | before | after |
| --- | --- | --- |
| long tasks during the drag | 65, ~700 ms each | 4 |
| frame time p95 | 750 ms | 33 ms |
| per tick: meshes rebuilt / document copies | 377 / 2 | 0 / 0 (one copy per drag) |

Selection outline (same setup, view idle, frame-rate limit off so frame time shows the cost):

| | before | after |
| --- | --- | --- |
| frame time p50, nothing selected | 1.0 ms | 1.0 ms |
| frame time p50, floor selected | 4.2 ms | 1.9 ms |
| outline pass per frame (floor, or all 377 meshes) | ~1.6 ms, O(scene) | ~0.24 ms, O(selection) |

Matrices (same setup; after the outline fix):

| | before | after |
| --- | --- | --- |
| frame time p50, nothing selected | 1.3 ms | 0.9 ms |
| frame time p50, floor selected | 2.1 ms | 1.3 ms |
| matrices composed per frame | every object (~5 500) | the scene's non-node children |

Node culling (same setup; after the matrix fix):

| | before | after |
| --- | --- | --- |
| frame time p50, nothing selected (sample map in view, zoo out of it) | 1.0 ms | 0.6 ms |
| frame time p50, floor selected | 1.5 ms | 1.1 ms |
| frame time p50, the whole zoo in view | 13.9 ms | 14.7 ms (noise: nothing to cull) |

Draw batching (same setup; after node culling):

| | before | after |
| --- | --- | --- |
| frame time p50, the whole zoo in view | 13.9 ms | 4.4 ms |
| draw calls, the whole zoo in view | 2 390 | 657 |
| frame time p50, sample map in view / floor selected | 1.0 / 1.5 ms | 0.6 / 1.0 ms |

Model batching (same setup; after mesh and helper batching):

| | before | after |
| --- | --- | --- |
| draw calls, the whole zoo in view | 657 (554 model parts) | 207 |
| frame time p50, the whole zoo in view | 4.4 ms | 2.2 ms (1.5–2.2 across runs) |
| frame time p50, sample map in view | 0.6 ms | 0.6 ms |

Gizmos (sample map, then cache_zoo with the floor selected):

| | before | after |
| --- | --- | --- |
| material version bumps per frame, translate / scale / component gizmo | 14 (7 handles × 2) | 0 |
| TransformControls update per idle frame | every frame | only on change |
| frame time p50, floor selected on cache_zoo (translate gizmo) | 1.3 ms | 0.7 ms |
| frame time p50, sample map: none / translate / scale / rotate / face gizmo | | 0.3 / 0.5 / 0.5 / 0.4 / 0.5 ms |

## Known costs still open

- `Scene` still walks the node list once per document change (cheap with the element cache, but O(N)).
- The 207 draws left with the whole zoo in view are one per distinct model look: the zoo is a
  catalogue of unique models. Fewer would need texture arrays (one draw per shader program).
- Models drawn with their CS2 programs (unlit maps in the lit modes) still draw one call per part.
- 2D wire views still draw one edge line per mesh (demand frame loop, so only on change).
- The selection outline's stencil passes draw each selected part on its own (cost ∝ selection,
  as in Hammer): selecting all 377 meshes costs ~3 ms a frame.
- A moved mesh rebuilds its own UVs every tick, because world-aligned UVs depend on the origin.
- Object Properties re-renders on every tick of a drag, as it shows the live origin.
