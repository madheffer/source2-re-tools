# Particle snapshot notes closed on branch md-vsnap (2026-12-25)

modeldoc_editor.dll 20261124. Paths are under `web/src/features/modeldoc/`.

## Closed

| marker | read | answer | port |
| --- | --- | --- | --- |
| `props/stream-choices.ts` header: the snapshot a modifier of a VSNAPList reads | 0x18008dc30, 0x1806a33a0, 0x1808677f0, 0x1808668a0, 0x1805717d0, 0x180866790, 0x180864220, 0x180867bd0, 0x180867910, 0x180868420, 0x180868f80, 0x1808662d0, 0x18008e050 | The list holds the names of the extracted snapshot (position, radius, skin0 ...), not those of the source file | `mesh-source/md-vsnap-extract.ts`, `md-vsnap-vertex-streams.ts`, `md-vsnap-snapshot.ts`, `props/stream-choices.ts` |
| MODELDOC_PREVIEW.md §4c: the VSNAP helper's mesh | 0x18069d290, 0x18008e1d0, 0x18008c810, 0x180b7da80 | The Stream Visualizer lists and draws a VSNAPFile's snapshot | `source-views/mesh-nodes.ts`, `hooks/use-stream-meshes.ts`, `source-views/snapshot-draw.ts` |
| MODELDOC_PREVIEW_TOOLS.md: MeshStreams, a helper with no drawing | 0x18008c810, 0x18008ca50, 0x18008be10, 0x180b117b0, 0x180b16e80 | Points, normals, rope, row numbers, stream list, error text | `hooks/use-snapshot-draws.ts`, `components/ModelDocSnapshots.tsx`, `components/StreamTexts.tsx` |
| `mesh-source/md-mesh-streams.ts`: the inverse, last bit | 0x180531c20, 0x180531810 | The elimination hammer.dll has too (`lib/geometry/invert44.ts`) | `inverseTranspose` |

## Confirmed

- Nodes without a file: 0x1808f3210, 0x18069d650, 0x18069d360 (compile only). `mesh-source/md-vsnap-particles.ts`, called by nothing yet.
  A particle's colour byte is multiplied by 255.0 there (0x18069dabd), so 200 is stored as 51000.
- `angle_streams_are_radians` and `cull_unskinned_verts` change nothing: 0x1806a33a0 never passes the first on, none of the functions above
  reads the second.
- The dll's own code gives the same streams, names, counts, errors and log lines, bit for bit, on random meshes
  (`tools/re/meshutils/snapshot_extract_emu.py`; 30 cases are kept in `mesh-source/md-vsnap-extract.vectors.json`).

## Not closed

- A skinned point follows the compiled model's bind pose and the Model Rotation; an animated pose does not reach it here.
- The order of a vertex's corners after mesh ops that relink them: the flattened mesh gives them by face order. It shows only where an
  integer, a colour or two equal weights differ between a vertex's corners, and in the last bit of a mean.
- A quaternion corner stream becomes zeros (Hammer: 0x18055c7c0). No source loader makes one and the extraction reads none.
