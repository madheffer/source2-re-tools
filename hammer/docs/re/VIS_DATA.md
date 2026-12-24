# Compiled vis data (Map > Load / Clear Compiled Vis Data)

Addresses: hammer.dll build 20261112, unless another dll or build is named.

## 1. Port files

| file | what |
| --- | --- |
| `web/src/lib/vis/vvis-file.ts`, `los-file.ts` | the two files |
| `web/src/lib/vis/cluster-boxes.ts`, `voxel-mask.ts` | clusters → boxes |
| `web/src/lib/vis/cluster-pieces.ts`, `cluster-geometry.ts` | boxes → faces and edges |
| `web/src/lib/vis/cluster-pvs.ts`, `cluster-colour.ts`, `sight-lines.ts`, `ray-boxes.ts` | sight, colours, lines, hit tests |
| `web/src/lib/vis/vis-set.ts`, `vis-pack.ts` | one map's data, packed for the GPU (browser-only layout) |
| `web/src/features/vis-data/` | commands, load, nodes, looks, draw order, drawing, picking, lasso, grow / shrink, progress dialog |
| `tools/thumbsrv/VisData.cs` | `GET /vis?map=<name>[&los=1][&size=&time=]` (the open file's, so the map of its own addon is read, not one of the same name): the vpk's `world_visibility.vvis_c`, the `.los`; `x-file-time` header; 404 body `vpk`, `vvis` or `los` |

## 2. Load and clear

**Menu** (0x1801d18c0). Load is enabled with an active session whose world is the one being edited; Clear also needs a
CMapVisData in the map. No view toggle for vis data was found.

**LoadVisClusters 0x1801498e0.** session+0x260 is the map's asset; a map never saved has none and the command returns
without a word. Then, in this order, in one undo record "Load Vis Data" (it stays when a later step fails):

1. 0x1801496d0 removes the vis nodes that are there.
2. No compiled vpk: box 0x401 "Could not find map vpk file. The map must be compiled to preview visibility."
3. Progress "Loading vis data" 0. No resource: box 0x401 "Unable to load vis data for map: …".
4. "Loading lines of sight" 10. No `.los`: box 0x101 "Could not read los file: …"; the load goes on. A `.los` more than
   0x708 s older than the vpk: box 0x101 "Los file: … is older than the vpk file. …"; it is still used.
5. CMapVisData (0x180a05110) is added under the edit scope; Step_LoadingNodes 0x180a051e0 takes progress 10..90
   ("Loading Nodes" at leaves with i % 100 = 0, "Loading clusters" every 20 clusters).
6. "Adding lines of sight" 95 (0x180a04ec0, only with a `.los`), "Done" 100.

The progress dialog (0x180135080, flags 1) is frameless, application modal, 300 x 60, without a cancel button; a value
below 1 keeps the last one (0x180135260).

**DeleteVisClusters 0x1801497b0**: undo "Clear Vis Data"; the CMapVisData nodes (type 9, 0x180152cf0) go (0x180880d70).

Browser-only: the file work is the server's, the building runs in a worker, and the nodes are added once, when the set
is complete (Hammer adds the CMapVisData first and fills it while the modal dialog is up).

## 3. Files

**`maps/<map>/world_visibility.vvis_c`** (inside `maps/<map>.vpk`): a resource, version 7 (worldrenderer.dll 20261124
0x180024360 makes a stand-in of any other version: two clusters, one voxel mask that points into memory it never
writes, so what Hammer then shows is undefined; the port says "Unable to load vis data" instead, a deliberate
difference), blocks RED2, DATA (binary KV3) and VXVS (the arrays).

| DATA key | hammer reads at | content |
| --- | --- | --- |
| `m_NodeBlock` | +0, count +0x70 | 8 bytes a node: bit 0 leaf, `>> 1` first child or first region; byte 4 the region count |
| `m_RegionBlock` | +8 | 8 bytes: bits 0-14 cluster, 16-39 the node whose box is divided, 40-63 mask index |
| `m_MasksBlock` | +0x28 | 64 bits: a set bit is a voxel of the cluster, x + 4 y + 16 z |
| `m_nVisBlocks` | +0x10 | the PVS, `m_nPVSBytesPerCluster` bytes a cluster |
| `m_nBaseClusterCount`, `m_nPVSBytesPerCluster` | +0x40, +0x44 | |
| `m_vMinBounds`, `m_vMaxBounds` | +0x48, +0x54 | the root node's box |

**`maps/<map>.los`** (path ID "GAME", 0x180149d00: beside the vpk; local builds only). Writer visbuilder.dll 0x18004ad42 (path 0x180047842): uint32
count, then count x 0x18 bytes, two Vectors (start, end).

An ordinary build writes no `.los`. CS2's gameinfo has `DeterministicBuild "1"`, which picks the newer sight pass
(0x180019760); that one never hands its rays to the writer. Only resourcecompiler's `-oldvis` gives the writer lines
(0x18004abb4). So with a map built the usual way the load stops at step 4's box, in Hammer as here. Checked against a real file
(2026-12-23): addon_template's map built with `-fshallow -world -vis -oldvis`, 298,596 lines, 7,166,308 bytes = 4 + 24 a
line, all finite and inside the map.

## 4. Clusters → boxes, faces, edges

Step_LoadingNodes 0x180a051e0 walks the octree (0x180a04f80: child bit 0 / 1 / 2 = upper half in x / y / z, float32
centres). Each leaf's regions add boxes to their cluster: the mask is taken apart greedily along x, y, z (0x180c3d090,
which starts from ~mask; bounds 0x180c3cd10). A cluster gets a node only when it has a box (0x180bb1cb0).

SetBoxes 0x180bb24a0 rounds the boxes to whole units, keeps their bounds (+0x49c, +0x4a8), cuts them into pieces that
share no volume (0x180bb0ef0, 0x180bb2ed0, 0x180bb3370), keeps the outside faces (0x180bb0b10, 0x180bb2b40) and the
outline edges (0x180baf8c0, 0x180bb01d0). SetPVS is 0x180bb2ce0.

| map | clusters with boxes | boxes | quads | edges |
| --- | --- | --- | --- | --- |
| lobby_mapveto | 66 of 68 | 8,614 | 24,180 | 47,183 |
| ar_shoots | 4,094 | 95,995 | 572,499 | 988,065 |
| de_dust2 | 4,094 | 137,043 | 727,054 | 1,288,081 |
| de_cache | 4,094 | 244,624 | 1,235,682 | 2,229,813 |

## 5. The node classes

CMapVisData (vtable 0x181796260) holds its clusters by index (+0x498, vf83 / vf84). CMapVisCluster (vtable 0x1817fa648,
constructor 0x180bae5d0, index -1) is named "Vis Cluster %i" (vf187 0x180baea70); vf188 returns the boxes' bounds.
Both are selectable by a click; vf144 is 0 (no gizmo); vf51 is 0 (0x18009db60), so nothing pins to them: Pin Objects
makes its undo record and no pin (0x180868070). A copy is a new cluster with index -1 and no boxes.

- **Pick** (at_d8 vf0 0x180baefb0): the cluster's bounds, then each box's entry point. A ray that starts in a box hits it at
  distance 0 (0x180c37a20 over IntersectRayWithBox 0x180bfe1b0, tolerance 0, float32); a view's pick drops that with all
  that is nearer than its near distance (0x18142a170). The segment is 65,536 units long (AddPickRay 0x18016efb0 → 0x181420e60).
- **Traces of the tools**: the hit test reads no flag but "first ray only", and the walk 0x18086ca90 calls it when flag bit
  7 is set and bit 6 clear. So clusters stop the block (0x90), entity, walkable and paste traces (0x80) and Move Object
  Down by Trace (0x880, 0x1803a45a0), which has no near distance: an object whose top is in a box moves up by its own
  height; a selected cluster stops none (flag 0x800, 0x18142a280). The Light handles' hover is stopped by them too.
- **Nudge** (0x1803a52e0) asks the selection set's vf26 for bit 1 first, so a cluster is not nudged or turned.
- **Box / lasso** (0x18015e160): the CMapVisData is taken when every visible child is.
- **Grow / Shrink Selection** (0x1800ce5c0 / 0x1800ce6b0, keys = and - of the object selection tool; vf38 0x180935500 /
  vf39 0x180938340): Grow adds the nodes of vf175, which only CMapVisCluster overrides (0x180baf400: the clusters it
  sees). Shrink removes the selected nodes that the fewest selected nodes name.

## 6. Drawing

CMapVisCluster::vf2 0x180baeae0, the same in 3D and 2D:

| state | faces | edges (2 px) | layer |
| --- | --- | --- | --- |
| nothing of the vis data selected | own colour, alpha 32 | own colour, opaque | 0 |
| selected | selection colour, alpha 128 | selection colour, opaque | 0xd |
| not selected, a selected one is in its PVS | own colour, alpha 32 | (0x10, 0xe0, 0xe0, 0x80) | faces 0, edges 0xc |
| not selected, none is | (0x60, 0x60, 0x60), alpha 32 | (0x40, 0x40, 0x40, 0x80) | 0 |

The own colour is a hash of the index. The PVS loop skips the row's first set bit. 32 is the ConVar hammer_vis_opacity's
default (registered 0x180057f80); the browser has no console, so it is a constant. Selecting the CMapVisData or an
ancestor selects every cluster. There is no outline pass on clusters.

CMapVisData::vf2 0x180a04670: with exactly two of its clusters selected, the lines of sight that touch both, green
(0x20, 0xff, 0x20), 1 px, no depth test (hit tests 0x180bb2090, 0x180c38650, whose `rcpps` step is ported with the
processor's table, `lib/tier0/rcpps.ts`).

**Order.** Hammer makes its tool layers in 0x181444d80 from the table that 0x181444fc0 builds. The opaque ones get layer flag 2 (0x181444e54), the
translucent ones 1 (0x181444e4d).
- Flag 1 sorts the whole layer (scenesystem 20261124 0x18010c730): translucent draws go farthest first by
  0x7fffffff - trunc(distance x 100). A 2D camera stands 56755.84 / 2 before the origin (0x180171540).
- Flag 2 skips both the distance key (gather 0x1800f3b10) and the sort (0x1800ed4c0). Render mode 5 draws into layer 4,
  `Tools_Unlit_Opaque`, so the plain clusters' edges go in the order of their scene objects. Clusters share edges, and with equal
  depths (LessEqual) the last one's colour shows: the cluster with the highest index among those drawn.
- Hammer itself is not fully fixed here: it makes the scene objects of new nodes in parallel batches (0x181443d50), so two batches can swap places from one load
  to the next. The port keeps the order of the indexes.

Browser-only: all clusters of a map draw from one integer texture array, in chunks of 32 quads, one instanced draw per
pass. An edge that a later cluster holds too is drawn only when that cluster is not (`edge-owners.ts`; 40 % of de_cache's
edges, the same picture); a 2D view leaves out the edges along its axis, which have no length. A selection change repaints a small colour texture. The bytes leave main memory once uploaded, so after a lost
WebGL context the clusters are not drawn (they still take clicks) until a new Load.

## 7. Saving

Neither class is saved: vf51 (0x198) is `return 0` (0x18009db60) in both vtables, and CMapNode's PreSave 0x180851dd0 puts back
only the children for which it is true (`lib/vmap/saved-children.ts`; the visibility rows the same way, 0x180b74770). The save
restores the children afterwards (vf126 0x180852140), so the open document keeps its vis data.

## 8. Performance

p95 / max in ms over 24 runs each, production build, headless Edge, models drawn. "CPU" is the operation with the frame that
shows it; "GPU done" lasts until the GPU has finished that frame.

- **cache_zoo** with de_dust2's vis data (4,094 clusters, 137,043 boxes), camera inside the map. Measured before the chunks of 32 quads and before the covered edges were left out; not measured again.
- **de_cache's vis data** (4,094 clusters, 244,624 boxes, the largest tried) in the small tool scene.

| operation | cache_zoo: CPU | GPU done | de_cache: CPU | GPU done |
| --- | --- | --- | --- | --- |
| Select a cluster | 11.7 / 18.3 | 22.2 / 24.1 | 8.3 / 15.6 | 16.9 / 17.1 |
| Change the selected cluster | 6.4 / 6.4 | 19.3 / 25.7 | 3.0 / 3.4 | 8.1 / 8.6 |
| Add a second cluster (300,000 lines of sight) | 13.8 / 15.9 | 23.0 / 24.8 | 14.0 / 17.3 | 16.2 / 18.7 |
| Clear the selection | 5.4 / 5.4 | 16.3 / 17.9 | 3.7 / 3.8 | 7.4 / 8.7 |
| Select the CMapVisData | 7.5 / 7.6 | 18.4 / 18.6 | 5.2 / 5.4 | 10.4 / 10.5 |
| Click test (3D) | 4.6 / 6.8 | 19.1 / 19.2 | 0.8 / 1.9 | 1.7 / 2.9 |
| Grow Selection | 12.6 / 13.4 | 24.5 / 24.5 | 11.6 / 13.1 | 16.1 / 19.0 |
| Shrink Selection | 26.4 / 26.5 | 36.7 / 36.8 | 19.8 / 22.6 | 22.5 / 24.3 |
| Camera turns (3D) | 3.7 / 3.7 | 25.6 / 25.8 | 0.9 / 1.2 | 4.8 / 5.1 |
| Camera turns (3D), one selected | 4.1 / 5.0 | 25.3 / 25.5 | 0.9 / 0.9 | 4.6 / 4.7 |
| Camera turns over the whole map | - | - | 2.5 / 2.6 | 24.2 / 24.2 |
| View pans (Top) | 2.2 / 2.3 | 5.7 / 6.2 | 1.1 / 1.3 | 6.9 / 25.5 |
| Clear Compiled Vis Data | 16.7 / 20.7 | 17.7 / 21.8 | 10.5 / 15.3 | 12.1 / 16.5 |
| Undo of the clear | 14.6 / 14.9 | 26.9 / 27.2 | 9.7 / 10.7 | 32.9 / 34.0 |
| Undo of the load | 13.1 / 13.4 | 14.3 / 14.4 | 6.7 / 7.8 | 7.7 / 9.9 |
| Redo of the load | 20.8 / 21.1 | 28.9 / 29.7 | 11.3 / 18.4 | 43.5 / 44.0 |

The lines of sight were 300,000 made-up ones. In the table the operation with its frame stays under 27 ms. The de_cache column is
from 2026-12-23, with the covered edges left out: the undo of a clear went from 43.7 to 32.9 ms until the GPU is done.
The redo of a load (43.5) was measured before its last fix: a cluster was selected, and the selection box's dimension lines moved a
frame late, so both views drew twice. After that fix there are only two runs, both beside a running CS2, so neither settles it:
the first had every operation at p95 30.5 or less until the GPU was done (redo of the load 28.7 / 28.9); in the second, with more
load on the PC, five went past 40 (select a cluster 48.6, add a second 45.6, shrink 43.7, whole-map camera 43.5, select the
CMapVisData 42.1; CPU of add 45.0 and shrink 41.5) and it was cut off before the undo and redo rows. **Still to do: a run of the final build on a quiet PC**, on
de_cache and cache_zoo, and the picture comparison of the 2D views after the edges along the axis were left out.
Tried on that view: a lighter vertex shader (no gain), 32 instead of 64 quads a chunk (10 % less, kept), edges that lie end to
end joined (a third less, not kept: another cluster's colour won on shared edges).
A hover trace that ends on a cluster takes p95 0.7 ms (cache_zoo, 60 points). While a map's vis data loads (3 s) the
longest gap between two frames was 32 ms (4 loads).

What keeps it there: docs/PERFORMANCE.md "Thousands of nodes at once". Cleared vis data keeps its draws, hidden, for
undo and redo until the next load.

## 9. Differences and what is not verified

- `/vis` looks in `csgo_addons/*/maps` (the newest first), then the workshop item, then `csgo/maps`. The output of the app's own server build is asked for too
  (`GET /api/build/vis`, `vis-source.ts`); of the two compiled files the one written last is read. An open file that lies under `content/` is known by its size and write time, and its own compiled map is then the only one
  read; two addons that hold the same untouched file (a template) cannot be told apart. It was run through the CLI (`--vis`), not over HTTP.
- Compared with Hammer's own machine code on this PC (Ryzen 7 7800X3D): 0x180c38650 gives the same answer in 4,194,304
  of 4,194,304 cases, 0x180c37a20 the same hit, distance and side in 400,000 of 400,000. `rcpps` differs between
  processors, so on another one Hammer itself may answer a grazing line differently.
- A vvis file of another version than 7 shows a message instead of Hammer's stand-in (§3): that one is made of memory the
  engine never writes, so it has no defined content to match.
- Messages name `maps/<session file name>`, not a sub-folder below `maps/`: a browser's FileSystemFileHandle gives a file's name
  and no folder, and a map of the account has none.
- The nudge gate was run in the browser on 2026-12-23: arrow keys move a prop and leave a selected cluster in place.
