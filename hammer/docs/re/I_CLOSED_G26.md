# G26 [I] items (2026-12-23)

Closed by reading the binary; every row was read a second time by an agent that had not written it, and only what stood
after that check counts. Rules as in `I_CLOSED_G24.md`: the marker's question is answered by code or data that was read, the
port does exactly that, nothing of the question is left. Counted in rows; one row can stand for several markers.

| list | area | closed | listed there, not counted |
|---|---|---|---|
| `I_CLOSED_G26_ENGINE.md` | engine buffers, light, materials, particles, text | 33 | E8, E19 (were [O]), E20 (was [D] and wrong), E32 to E34 and E41 (closed, but never tagged), E35 (partly closed) |
| `I_CLOSED_G26_MDW.md` | ModelDoc widgets and documents | 12 | row 3: the number format of the user's Windows cannot be read by a page |
| `I_CLOSED_G26_HAM.md` | meshes, overlays, views, tools | 12 | row 1, narrowed |
| `I_CLOSED_G26_MDP.md` | ModelDoc preview | 12 | |
| `I_CLOSED_G26_REST.md` | physics tool, Fast Texture, bind chains | 4 | row 2: an instance nested in a copied target; row 6: thumbnails are still approximate |
| `I_CLOSED_G26_DOC.md` | slots of the map node vtable | 30 | 131, 132 (answered earlier) |
| total | | **103** | |

The 30 of `_DOC` are notes about Hammer's classes, not port features. Four of them (50, 51, 75, 92) showed that the port did
something else, and it was changed. The other 73 are questions about what the port does.

Not in the count:
- **Confirmed** (read, the port already did it): 40 engine rows, 1 HAM, 1 MDP, 7 REST.
- **Stale notes** removed: listed in each file.
- **Narrowed or not closed:** listed in each file with what is left.

Fixed on the way, without an [I] marker: Check for Problems looks names up in the whole map, not in the checked nodes
(MAP_CHECK.md, "Where names are looked up"); Convert Instance To Prefab copies the target itself. These two were written
after the last check and read by one agent only.

## State of the checks

- `npm test`, both tsc configs, the layout check and the production bundle pass on the branch.
- Not looked at in a browser: CS2 was running, so no Edge was started. That covers every change to what is drawn or clicked.
- No performance was measured. New work on edit paths: the live-node hook before an undo record (`write-hooks.ts`), empty
  unless a physics simulation runs.
- The shared thumbsrv has to be restarted with this code: `/shaderinfo` needs `staticRules` (AnswerVersion 4), and the model
  sequence routes are new.
