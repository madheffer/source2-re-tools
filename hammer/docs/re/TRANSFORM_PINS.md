# Transform pins (hammer.dll build 20261112)

All addresses are build 20261112 (Ghidra "/hammer.dll"). [D] = read in the decompile, [I] = inferred,
[F] = seen in files. Starting point: TOOLBAR.md Appendix A §2 (the setting, field offsets) and DOCUMENT.md
(the `transformPin` attribute). This doc settles the commands, the follow logic, the drawing and the
property rows, and says what the browser port does.

## 1. Data

### 1.1 The element [D + F]

`CMapNodeTransformPin` derives from `CMapNodeReference` (a node handle). It is the node's embedded
property `transformPin` (node+0x1a0), registered in `CMapNode::RegisterEmbeddedProperties` 0x180861b30 as
group "Transform", display name **"Pinned To"**, with this help text: "A node may be 'pinned' to another
node, causing its transform to be computed relative to the target node, …" (the full text is in
`PinProperties.tsx`).

| attribute | owner table | type | offset | label / default |
|---|---|---|---|---|
| `referenceName` | CMapNodeReference 0x180b6e7e0 | string | | "" |
| `targetReferenceID` | CMapNodeReference 0x180b6e7e0 (setter 0x180b707a0) | uint64 | +0x10 (handle id) | the target's `referenceID`, 0 = none |
| `offsetOrigin` | CMapNodeTransformPin 0x180b44240 | vector3 | +0x30 | "Offset Origin", 0 |
| `offsetAngles` | 0x180b44240 | qangle | +0x3c | "Offset Angles", 0 |
| `pinAngles` | 0x180b44240 | bool | +0x49 | "Pin Angles", **true** |
| `twoWay` | 0x180b44240 | bool | +0x48 | "Two way pin", false |
| re-entrancy guard | — | byte | +0x4a | — |

On disk [F, 162 901 elements in 431 local .vmap files]: always a `DmElement` named `transformPin` with
exactly these six attributes in this order, placed right after `transformLocked`. Every one of them had
target 0. In the local maps no node is actually pinned, so a pinned file has not been seen. The element
always exists on Hammer-written nodes.

Owner = `CBindTargetDescriptor::GetClassName(pin)` (misnamed: it returns the owning node). Target =
`FUN_1807570a0(pin)` (the handle resolved through the document, null when the id is not a live node).
`FUN_180865590(node)` = node's pin target.

### 1.2 Helpers [D]

- `FUN_180861950(node)` = `node+0x3c8` (int). Non-zero makes the pin logic skip the node. It is read as
  the node's transform-scope mode [D] (2026-12-11; was [I] "being transformed"): BeginScope 0x180850af0 writes it on
  the node and every child; a gesture opens it on the selection (TOOLBAR.md §2.3; test pin-scope.test.ts).
- `FUN_180866be0(node)`: walk the parents (+0x198) up to the node whose vf32 (IsWorld) is true, then test
  `FUN_18092e0c0(world)` on it and its ancestors. If true, ApplyPin runs even with pins disabled
  [D] (2026-12-11; was [I] "an evaluated prefab/instance world"): true only while an ancestor world's load counter
  (+0x2e10) is up, in the post-load passes (TOOLBAR.md §2.3). The browser treats it as false: no edit runs there.
- `FUN_180866d90(node)` = `node+0x1f0 != 0` (selected). Visible = `node+0x370`.
- `FUN_180860290(a, b)` "a depends on b": `a == b || (parent(a) && dep(parent(a), b)) || (target(a) &&
  dep(target(a), b))`.
- `FUN_180b437d0(node, target)` CanPin = `node && target && !dep(target, node)`. `vf7` 0x180b45ad0 (the
  handle's validate-target hook) is the same test.

## 2. The matrix work [D]

The transforms are the node's vf20 (0xa0) matrix and its inverse (0xa8).

```
ApplyPin 0x180b470d0 (pin):
  if pin+0x4a: return;  pin+0x4a = 1
  W = target.M * Matrix(offsetAngles, offsetOrigin)         // 0x180bf51f0 builds, 0x180bf88a0 multiplies
  if !pinAngles: owner.vf 0x88 SetOrigin(W.origin)
  else          owner.vf 0x350 SetOriginAndAngles(W.origin, MatrixAngles(W))   // 0x180bfc760
  pin+0x4a = 0

RebaseOffset 0x180b46fd0 (pin):
  offsetOrigin = offsetAngles = 0
  M = target.Minv * owner.M
  offsetOrigin = M.origin;  if pinAngles: offsetAngles = MatrixAngles(M)
  owner.vf 0x760(1)  (InvalidateRender)

TwoWay 0x180b45d30 (pin)  — called by the owner's OnTransformChanged:
  if pin+0x4a: return;  pin+0x4a = 1
  if target && target+0x3c8 == 0:
    if !S.transformPins || !twoWay: RebaseOffset(pin)
    else: T' = owner.M * inverse(target.M * O) * target.M      (= owner.M * O^-1)
          SetOrigin / SetOriginAndAngles on the target as in ApplyPin
  pin+0x4a = 0
```

`ClearOffset` 0x180b43800: if any of the six offset floats is non-zero, zero them and call ApplyPin.
It ignores the setting.

## 3. When pins act [D]

`CMapNode::OnTransformChanged` 0x180851510 (reason 3 from SetOrigin / SetAngles / SetScales, or 0):
InvalidateRender, then **TwoWay(own pin)** for reason 3 or 0, vf 0x768, then `FUN_1808670d0` /
`FUN_180867640` notify the node's listeners. Every pin whose target is this node gets **vf4**:

```
CMapNodeTransformPin::vf4 0x180b45ec0 (target moved):
  owner = pin.owner; if !owner || owner+0x3c8: return
  for p in ancestors(owner): if target(p) && target(p)+0x3c8: return
  if !S.transformPins (0x180847b60) && !FUN_180866be0(owner): RebaseOffset(pin)
  else ApplyPin(pin)
vf3 0x180b45cd0 (handle (re)linked, arg 0): unless FUN_180866be0(owner): RebaseOffset(pin)
vf5 0x180b45f80: owner.InvalidateRender(1)
```

What this means for the port:
- When the target moves and pins are on, the owner follows. Its own OnTransformChanged then cascades:
  pins on the owner follow too. Its own two-way step is blocked by the guard.
- When the target moves and pins are off, the owner stays where it is and its offset is re-based.
- When the owner moves (and its target is not moving), the offset is re-based. With pins on and a two-way
  pin, the target is moved instead and the offset holds.
- When owner and target move together (both in the gesture), neither step acts during the drag. When the
  gesture's scope ends, EndScope 0x180934600 runs the pins once more and the owner takes its new offset (pin-scope-end.ts).

## 4. Commands (context ToolSelection) [D]

| command | key | handler | behaviour |
|---|---|---|---|
| PinSelectedObjects | X | 0x1803a3820 | < 2 selected → prompt "Must select at least two objects. The selected objects will be pinned to the last selected object." (level 4); else PinTo(all but last, last) |
| PinToObject | Alt+X | 0x1803a3690 | first view whose vf 0x18 is true (none → nothing); no selection → "Must select one or more objects to attach to the object under the cursor."; object under cursor `0x1803a32e0` (view trace vf 0x68, first hit whose vf8 holds; the hit node itself, not its selection root) null → "No object under cursor. Move the cursor over an object to attach the selected objects to it."; selected (selection vf 0x50) → "Cannot attach the selected objects to one of the objects in the selection. Cursor must be over an unselected object"; else PinTo(selection, it) |
| UnpinSelectedObjects | Ctrl+Alt+X | 0x1803a38f0 | the selected nodes with a target; none → "Selection contains no attached objects. Nothing to detach." (level 3); else undo **"Detach Objects"**, per node MarkElement and `FUN_180869750` → `0x180b6e740` (handle id = 0, the offsets stay) + InvalidateRender |
| ClearPinOffset | Alt+C | 0x1803a3bd0 | no selection → "Cannot clear offset, no selected objects." (level 3); else undo **"Clear Pin Offset"** (recorded before the loop), per selected node `FUN_18085f150` → ClearOffset; then selection vf 0x160 / 0x248 and tool update 0x1803a9d80 |

`PinTo` 0x1803a3410(tool, list, target): keep the nodes with CanPin(node, target). If none, prompt "None of
the selected objects can be pinned to the target object. This may be because doing so would create a
circular reference." (level 4). Otherwise undo **"Pin Objects"**, then per node MarkElement and
`0x180868070(node, target, 0)`. That call needs `target.vf118` (IsClickSelectable) and then sets the
handle (`0x180b707a0`: unchanged if it is the same id, else validated by vf7). With arg 1 it would also
ClearOffset. Then InvalidateRender. The handle link calls vf3(0), which re-bases, so the node stays where it is [D]
(2026-12-11; was [I] path not read): 0x180b707a0 returns for the same id; with the handle attached (+0x18) it
registers it in the world (0x18092e780, the world's +0x2b68 map by context name) and that ends in 0x180b6fb90(handle,
world, node, 0), which, when the resolved node changes, swaps the referrer links (0x1808696f0 / 0x18085c990) and calls
handle vf 0x18 = vf3 0x180b45cd0 with 0 → RebaseOffset. Port: pin-commands.ts pinTo; test pin-objects.test.ts.

Tool Properties enable rules (tool_panels.json): Pin Selected = selection > 1. Unpin Selected and Clear
Pin Offset = a selected node has a pin (`0x180865580`).

The setting `HammerApp/ToggleTransformPins` (Shift+Alt+P), S+0x49, default on, is not saved
(TOOLBAR.md A §2.2).

## 5. Drawing, 0x180b46250 (pin, render ctx) [D]

```
if S+0x2d (game objects only) || !S+0x37 (show helpers) || !S+0x49 (pins) || ctx+0x40 == 4: return
owner, target non-null, both visible (+0x370), owner or target selected (+0x1f0)
o = owner.M.origin, t = target.M.origin, d = |t - o|
ctx state 10
d > 4:  state 6, line width 2.0, line o→t, colour 0xc0ff8080 at o, 0xc080ffff at t (0x181415c40)
d > 8:  state 0xf; n = normalize(t - o), m = (o + t)/2
        arrow m+n → m+3n, size 1.0, 16, colour 0xffa0e0e0 (0x181413f60)
        twoWay: arrow m-n → m-3n, 0xffe0a0a0
marker(owner.M, 16, 2.0, 0xfff81010); d > 1: marker(target.M, 16, 1.8, 0xff00e0e0)
marker 0x180b43880(M, h, r, c): push M; sphere at (0,0,h) radius r, 12×12, colour c (0x181419250);
        0x18141b690(2, (0,0,0)…(0,0,h), 0.05, 0.33, 12, 0xffc8c8c8) — a grey needle [D: 0x18141b690 gives ring i of n the radius i/(n−1)·(r1−r0)+r0 (ring 0 = r0, call returning to 0x18141b9a1; the loop's call returns to 0x18141ba91): 0.05 at the node, 0.33 at the head; port `pin-marker.ts`, test `pin-marker.test.ts`]
```

Colours are 0xAABBGGRR words: line owner end (128,128,255,192), target end (255,255,128,192), forward
arrow (224,224,160), back arrow (160,160,224), owner ball (16,16,248), target ball (224,224,0).
`ctx+0x40 == 4`: ctx+0x40 is the kind of the scene-object list the callback runs for (0x181444220 passes
0x1800ba410(list) = list+8 to the context init 0x18140e900); kind 4 is a view's "ScreenSpace" list, so the helpers skip
only the screen-space overlay [D, closed G21: [I_CLOSED_G21_VIEWS_PINS.md](I_CLOSED_G21_VIEWS_PINS.md) item 5].

## 6. Object Properties [D]

"Pinned To" is a CMapNode tool attribute in group Transform, so the Properties page shows it for every
node. Its element's attributes have the labels and help texts from 0x180b44240: "The relative position
offset of this node from the target node.", "The relative rotation offset …", "Should the pin apply to the
angles of this node. …", "If enabled, transforming this node will transform the target node …".

What the row edits [D 2026-12-10]: the "Pinned To" attribute (0x1824cb390, registered in 0x180861b30: name
`transformPin`, label "Pinned To", group "Transform", help text above, a visibility callback FUN_18086c9c0 = node
vf 0x368 || vf 0x398) is a `CConcreteToolAttrGetForModify<CMapNodeTransformPin, CMapNode>` (final vtable
0x1817657d8, RTTI `CAttr_m_TransformPin`) whose type (vf5 0x1800c60a0) is 0xe, a struct. Its struct table
(`CDefaultToolAttrTableForStruct<CMapNodeTransformPin>`, vtable 0x181765980) holds exactly the four attributes
0x180b44240 registers: offsetOrigin ("Offset Origin"), offsetAngles ("Offset Angles"), pinAngles ("Pin Angles"),
twoWay ("Two way pin"). There is no target attribute (the binary's RTTI lists CAttr_m_vOffsetOrigin,
m_vOffsetAngles, m_bPinAngles, m_bTwoWay and nothing else for the struct), so the Properties page cannot set or
change the pin target: that is only done by the Pin / Unpin commands. CToolAttrPropertyDomain vf5 0x18149ecb0
passes attribute type 0xe to the property editor.

The header row [D 2026-12-24; replaces a wrong reading, "an Editbox with <UNKNOWN>"]: the editor makes one item per row by its
kind (PE:0x1800140a0): 1 an attribute, 2 a struct (vtable PE:0x180109e28), 3 an array (PE:0x180109ec0), 5 a group. Only kind 1
goes through the value editor set-up PE:0x180020340 and the default editor choice PE:0x1800373a0. A struct has **no value
editor** (PE:0x180021360): a bold label, an expand box and its attributes under it, closed until opened (attr vf20
0x180863f00 reads the struct table's +0x24, which nothing writes). Its label is accented while one of its attributes differs
from a new node's (0x18140bc10: offsets 0, Pin Angles on, Two way pin off), and "Reset to Default" resets each of them
(0x1808697a0 → 0x18140c810); the target stays. Copy leaves the row out, Paste does nothing on it.
Port: `PinProperties.tsx`, `pin-attrs.ts`, `pin-values.ts`; the rows of an unpinned node store their values too (`pinRest`),
ApplyPin then has nothing to apply. Tests: `pin-values.test.ts`, `entities/row-default.test.ts`.

## 7. Browser port

| part | where |
|---|---|
| `MapNode.pin` {target id, offsets, twoWay, pinAngles}, only while it has a target | `web/src/types/document.ts` (shared) |
| load: resolve `targetReferenceID` against the nodes' `referenceID` | `web/src/lib/vmap/transform-pin.ts` `readPins`, called from `lib/vmap/load.ts` (shared) |
| save: write only what changed; a missing element is created after `transformLocked` with Hammer's defaults; unpin → target 0, the offsets kept | `transform-pin.ts` `writePins`, called from `lib/vmap/save.ts` (shared) |
| ApplyPin / RebaseOffset / TwoWay maths, mesh vertices turned with the angles | `web/src/features/transform-pins/pin-math.ts` |
| OnTransformChanged cascade (vf4, two-way, guards, "being transformed" = the gesture's nodes) | `pin-follow.ts` |
| gizmo hook: `editNodesPinned` replaces `editNodes` in `Gizmo.tsx` / `RotateGizmo.tsx` (one call each); index and gesture-start copies per chain id | `pin-edit.ts` |
| the four commands, prompts, undo texts | `pin-commands.ts`, registered from `app/register-commands.ts` |
| CanPin, the enable rule | `pin-rules.ts`; `features/tools/components/ToolPanel.tsx` reads it |
| helper drawing | `components/PinHelpers.tsx` + `pin-pairs.ts`, mounted in `viewport/components/Scene.tsx` |
| Pinned To: the struct row and its four rows | `components/PinProperties.tsx`, mounted in `entities/components/PropertyTree.tsx` |

Tests: `pin-follow.test.ts` (follow, rotate, pinAngles off, pins off, two-way, cascade, moved together,
mesh vertices, circularity, enable rule) and `lib/vmap/transform-pin.test.ts` (an addon map with
`transformPin` elements is byte-identical after a save with no edits; a pin round-trips; unpin keeps the
offsets).

## 8. Gaps and open points

- (settled 2026-12-24) **Scale and frames.** ApplyPin and RebaseOffset ask both nodes for vf 0xa0 (the target's inverse vf
  0xa8): CMapPoint 0x1809eb280, the world origin (+0xa0) and angles (+0xac), no scales and no parent composed. The port's
  (origin, `props.angles`) is that matrix; a scaled target or nodes under different parents make no difference.
- **Unresolved targets.** A pin whose target id is not a node of the map gives no `MapNode.pin`. Its
  element is saved untouched.
- (ported 2026-12-24) **Unpinned nodes** keep their offsets and flags (`MapNode.pinRest`): the rows show them, a re-pin starts
  from the flags, a save writes them.
- [D 2026-12-11] **Every transform path follows pins.** The follow is TwoWay 0x180b45d30, called by
  CMapNode::OnTransformChanged 0x180851510 (vf16, reason 3 or 0), which SetOrigin / SetAngles / SetScales call, so
  nudge, align, the Properties origin field, paste, snap to grid, trace down, reset and the box handles run it like
  the gizmos. Port: all of them write through `editNodesPinned` (nudge.ts, paste-command.ts, property-transform.ts,
  object-align-commands.ts, snap-to-grid.ts, trace-down-commands.ts, transform-reset-commands.ts, EditBoxHandles,
  gizmo-replay.ts, workplane/align.ts); test `pin-edit.test.ts` (a one-shot write drags the pinned node). Cost
  (cache_zoo, 30 runs, one-shot pinned write): own p95 2.3 / max 2.4 ms, to frame p95 50.4 / max 54.6 (idle 33.3).
  (was [I]: the other paths called `editNodes` and did not follow.) `+0x3c8` (TOOLBAR.md §2.3), `FUN_18092e0c0`
  and the vf3 link path are settled above; render pass 4 is settled in §5 (G21). "Pinned To": what it edits is read (§6, the four struct attributes, no target); the header
  row is an Editbox showing `<UNKNOWN>` [D] (§6).
- Terrain classes (vf53 SupportsTransformPin false) are not modelled in the browser.
- (ported 2026-12-24) **The rows** show for several nodes too, and the offsets are edited there: the setters 0x180b46d20
  (origin) and 0x180b46ce0 (angles) store a value that differs and run ApplyPin at once; 0x180b46f60 / 0x180b46f70 store the
  flags. Enabled (attribute vf 0x80 0x180b458d0, callback +0xc8): with a target (0x180b46fb0), Offset Angles with Pin Angles
  too (0x180b46f80). Several nodes whose answers differ: disabled (propertyeditor 0x1800106d0 clears the merged +0x70).
  Port: `pin-values.ts`, `components/PinProperties.tsx`; test `pin-values.test.ts`.
