# [I] items, G24 geometry package (2026-12-23)

Lines are those at d986b258. Addresses are hammer.dll 20261112 unless a build is named. Branch `i-items-g24-geometry`.

## Closed (the code changed)

| # | marker | question | answer | change | test, and where its numbers come from |
|---|---|---|---|---|---|
| 1 | `helpers/node-bounds-f32.ts:22` | a mesh's box under an active deformer | the box is taken over the lattice-deformed points: 0x180c1f750, 0x180c27ea0, 0x180c1fe90, 0x1809dcac0, 0x1808f3140 | `deformers/lattice-box.ts`, used by `meshBoundsF` and its readers | `lattice-box.test.ts`: 48 cases of the real 0x1808f3140 run in unicorn (`tools/re/navgen/lattice_box_emu.py`) |
| 2 | `helpers/helper-bounds.ts` (CLODHintHelper) | its box | 0x180b67c40, 0x1807e02d0, 0x180b675e0; a model helper without a model does not exist (0x1807e9ed0, 0x1807e46e0) | `helper-bounds.ts` | `helper-bounds.test.ts`: by hand from the disassembly |
| 3 | `polygon-mesh-writer.ts:71` = COLLISION_SUBDIV_UV.md 954 | when channel 1 is written | by its texcoord stream alone: 0x180ccae10, 0x180ccc220, table 0x181817af8, 0x1815dc010 | writer and `hasChannel` readers | `mesh-extras.test.ts`, `uv-channels.test.ts`: by hand from the disassembly |
| 4 | COLLISION_SUBDIV_UV.md 958 | channel 1's texture size | 0x1808c6210 → 0x1809eaf30 / 0x1809eae00 with the UV2 flag | `channel-texture-size.ts` | `uv-channels.test.ts`: by hand from the disassembly |
| 5 | COLLISION_SUBDIV_UV.md 1005 | channel 1 in Justify, Flip, Fit | 0x1808dfec0, 0x1808d6020, 0x1808e5cc0 | `mapFaceTexOn` | `uv-channels.test.ts` covers the per-channel size and parameters; Justify, Flip and Fit on channel 1 have no test each |
| 6 | `subdivision-writer.ts:85` | which stream a subdivision block belongs to | (type group, slot in group): 0x1815dec30, 0x1815dd550, 0x1808b5a80, 0x1808b6ab0 | `lib/vmap/subdivision-streams.ts`; tint / blend were read from the wrong stream on base maps | `subdivision-streams.test.ts`: tables read from the dll |
| 7 | `lscm-solve.ts:58` | how many components are locked | always at least four, width 2n − 4: 0x180d36430, 0x180d37690, 0x180d391b0, 0x180d33e90 | `lscm-solve.ts` | `lock-count.test.ts`: by hand from the disassembly |
| 8 | `hotspot-unwrap-chart.ts:208` | a chart with fewer uvs than corners | (counted as confirmed, behaviour is the same) does not happen: one uv per vertex (0x180d36df0, read at 0x180d2ac42) | the fallback is gone | none of its own: the removed branch cannot be reached; the existing hotspot tests pass |
| 9 | `deformer-commands.ts:9` | what Bake Mesh Deformers runs besides the lattice | 0x1808b9670's operation is made with record 0 (0x1808b96a0), so EndOperation 0x180caa260 runs no texture pass and no new normals; positions, normals and tangents go through 0x180c1fe90, 0x1808e7990 and 0x180cf4480 follow. First closed wrongly as "the listener's texture pass 0x1809a48d0"; corrected on re-check | `deformers/deformer-bake.ts`, `deformers/lattice-vectors.ts`, `op-face-flags.ts` | `lattice-vectors.test.ts`: 40 cases of the real function in unicorn, bit for bit; `deformer-bake.test.ts`: by hand from the disassembly |
| 10 | OVERLAYS_NAV_DETAIL.md 830 | how Localize re-poses its target | 0x1803b1340 reads frame, size and rotation back; 0x1803b3730 / 0x1803b4590 stretch and place it, no undo record | `overlay-brush.ts`, `overlay-brush-node.ts`, `overlay-tool.ts`. Also corrected: X0 is the view's up axis, T = X0 × N, steps use the local box, max(x, 0.001) instead of rounding, projection distance 2 · depth, origin lifted by depth · N, node angles | `overlay-brush.test.ts`, `overlay-tool.test.ts`: by hand from the disassembly |

## Confirmed, no code change

| marker | answer |
|---|---|
| DISPLACEMENT_TERRAIN.md 295 | pass 5's default mode = the context ctor's +0x264, view host vf 0x10 (0x18140ea8a, 0x18140ea94) |
| DISPLACEMENT_TERRAIN.md 459 | sc+0x14 set at 0x180187c63, zeroed at 0x1801866a5; `displacement-sculptor.ts` matches |
| DISPLACEMENT_TERRAIN.md 742 | stale line and weight after a failed fetch: 0x180cf7a18, 0x180cf7a6a, 0x180cf7b0d; `sculpt-smooth.ts` matches |
| DISPLACEMENT_TERRAIN.md 761 | 0x180cf68f0 reads verts[head(next(e))]; `centreTarget` matches |
| DISPLACEMENT_TERRAIN.md 776 | wsum is never 0: only caller 0x180cf7760 at 0x180cf8646 |
| SELECTION.md 1272 | HideElement = 0x1803a5dc0 arg 5, ported in `configuration-commands.ts` |
| MESH.md 56 | the undo bracket: 0x180384100, 0x18086e500, 0x18086dd10, 0x18152bcb0; one record per command |
| MESH.md 2744 | component selection state: 0x180910ea0, 0x180918ed0, 0x18091f960, 0x180910d00 |
| MESH.md 3451 | 0x18086e270 records a creation (type 2, 0x18152bb50); the faces are added with mode 2. The type 1 / 2 names in APP.md 528 / 544 were swapped and are corrected |
| OVERLAYS_NAV_DETAIL.md 797 | the class attribute values are the constructors' (0x1808ff430, 0x1808fbc40, 0x180904a50, 0x180903000), already in `overlay-template.ts` |
| APP.md 619 | CMapView+0x50 is the CToolManager: 0x18016d3b0, 0x180182005, 0x180135c5f |

## Narrowed

| marker | known | left |
|---|---|---|
| `helper-bounds.ts:153` | a helper before its model's load has the point box 0x1807eeb40 | which box the error model gives (resourcesystem.dll not read) |
| OVERLAYS_NAV_DETAIL.md 826 | Invert Aspect is +0x23e (0x180087c70 case 0x18 → 0x1803b0c60); Height Blend's handlers 0x1803b4cb0, 0x1803b5050, 0x1803b4ef0 | the name of material attribute 0xe57b56fb, which enables the group (0x1803b32a0); the two widgets are not in the panel |

## Read, not closed

| marker | why |
|---|---|
| `tonemap-params.ts:33` | helpers are remade at the end of the list (0x1808991e0, 0x180869060); the order after a load or an undo is not traced |
| `session-switch.ts:24` | Hammer deactivates and re-activates the session's tool (0x180137890, 0x180137350); the port switches to the selection tool, so a real difference stays |
| `load-session.ts:72` | the dispatcher's struct is known (0x180886800); its writers are not all told apart |
| `quick-hide-sets.ts:11` | looked at only: Hammer makes sets at the open prefab's root, the port keeps one list per session |

Not reached: MESH.md 3389, 3677, 2349, 3298; DISPLACEMENT_TERRAIN.md 883-884 (the terrain brush, not in CS2);
OVERLAYS_NAV_DETAIL.md 282, 701; SKYBOX.md 247, 265; WORKPLANE.md 86; SAVED_CAMERAS.md 196; APP.md 131; the
ASSETBROWSER.md and DOCUMENT.md rows.

## Open, found on the way

- 0x1808eaac0(mesh, 2) (after load 0x1809a2aa0 and in AssignMaterialToFaces 0x1808bb5a0) adds or removes channel-1
  attributes by material (0x1808dc410). The port keeps the file's streams.
- (Closed 2026-12-23) PerVertexLighting and its subdivision samples are kept when a mesh's topology is rebuilt.
- `node-local-box.ts` `boundsPoints` and the cordon-visibility bounds still use undeformed vertices.
- `deformed-geometry.ts` displays the undeformed displacement on the deformed cage.
- `viewport/scene-sets.ts`: an entity with an empty `model` does not get Hammer's default ±8 box.
- `viewport/comp-extrude.ts`: channel 1 uses channel 0's texture size.
