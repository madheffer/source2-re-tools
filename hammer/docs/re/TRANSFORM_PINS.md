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
  "being transformed by the running manipulation" [I: nothing that writes it was read].
- `FUN_180866be0(node)`: walk the parents (+0x198) up to the node whose vf32 (IsWorld) is true, then test
  `FUN_18092e0c0(world)` on it and its ancestors. If true, ApplyPin runs even with pins disabled
  [I: an evaluated prefab/instance world]. The browser treats it as false.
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
- When owner and target move together (both in the gesture), neither step acts and the offset holds.

## 4. Commands (context ToolSelection) [D]

| command | key | handler | behaviour |
|---|---|---|---|
| PinSelectedObjects | X | 0x1803a3820 | < 2 selected → prompt "Must select at least two objects. The selected objects will be pinned to the last selected object." (level 4); else PinTo(all but last, last) |
| PinToObject | Alt+X | 0x1803a3690 | first view whose vf 0x18 is true (none → nothing); no selection → "Must select one or more objects to attach to the object under the cursor."; object under cursor `0x1803a32e0` (view trace vf 0x68, first hit whose vf8 holds) null → "No object under cursor. Move the cursor over an object to attach the selected objects to it."; selected (selection vf 0x50) → "Cannot attach the selected objects to one of the objects in the selection. Cursor must be over an unselected object"; else PinTo(selection, it) |
| UnpinSelectedObjects | Ctrl+Alt+X | 0x1803a38f0 | the selected nodes with a target; none → "Selection contains no attached objects. Nothing to detach." (level 3); else undo **"Detach Objects"**, per node MarkElement and `FUN_180869750` → `0x180b6e740` (handle id = 0, the offsets stay) + InvalidateRender |
| ClearPinOffset | Alt+C | 0x1803a3bd0 | no selection → "Cannot clear offset, no selected objects." (level 3); else undo **"Clear Pin Offset"** (recorded before the loop), per selected node `FUN_18085f150` → ClearOffset; then selection vf 0x160 / 0x248 and tool update 0x1803a9d80 |

`PinTo` 0x1803a3410(tool, list, target): keep the nodes with CanPin(node, target). If none, prompt "None of
the selected objects can be pinned to the target object. This may be because doing so would create a
circular reference." (level 4). Otherwise undo **"Pin Objects"**, then per node MarkElement and
`0x180868070(node, target, 0)`. That call needs `target.vf118` (IsClickSelectable) and then sets the
handle (`0x180b707a0`: unchanged if it is the same id, else validated by vf7). With arg 1 it would also
ClearOffset. Then InvalidateRender. The handle link calls vf3(0), which re-bases [I: the link → vf3 path
through `FUN_18092e780` was not read], so the node stays where it is.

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
        0x18141b690(2, (0,0,0)…(0,0,h), 0.05, 0.33, 12, 0xffc8c8c8) — a grey needle [I: the radii]
```

Colours are 0xAABBGGRR words: line owner end (128,128,255,192), target end (255,255,128,192), forward
arrow (224,224,160), back arrow (160,160,224), owner ball (16,16,248), target ball (224,224,0).
`ctx+0x40 == 4` is a render pass id [I: which pass].

## 6. Object Properties [D]

"Pinned To" is a CMapNode tool attribute in group Transform, so the Properties page shows it for every
node. Its element's attributes have the labels and help texts from 0x180b44240: "The relative position
offset of this node from the target node.", "The relative rotation offset …", "Should the pin apply to the
angles of this node. …", "If enabled, transforming this node will transform the target node …". The
widget for the handle row (an object picker?) was not read.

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
| Pinned To rows (Pin Angles / Two way pin editable) | `components/PinProperties.tsx`, mounted in `entities/components/PropertyTree.tsx` |

Tests: `pin-follow.test.ts` (follow, rotate, pinAngles off, pins off, two-way, cascade, moved together,
mesh vertices, circularity, enable rule) and `lib/vmap/transform-pin.test.ts` (an addon map with
`transformPin` elements is byte-identical after a save with no edits; a pin round-trips; unpin keeps the
offsets).

## 8. Gaps and open points

- **Scale.** Hammer's node matrix includes `scales`, so a scaled target scales the offset. The browser
  bakes scale into mesh vertices and keeps no node scale, so pins ignore scale.
- **Frames.** Browser origins are flat (world) and the node's angles are `props.angles`. Hammer composes
  the parent transform (vf20 may be the local matrix, see DOCUMENT.md row 20). Pins across different
  parents will be off until the browser models parent-relative transforms.
- **Unresolved targets.** A pin whose target id is not a node of the map gives no `MapNode.pin`. Its
  element is saved untouched.
- **Flags of unpinned nodes.** Re-pinning a node starts from pinAngles = true / twoWay = false, not from
  the flags its element had. The Properties rows of an unpinned node are read-only defaults.
- **Commands as gestures.** Only the translate / scale / rotate gizmos and the pin commands run the
  follow logic. Other transform paths (nudge, align, the Properties origin field, paste) do not yet:
  they call `editNodes` directly and need `editNodesPinned` too.
- `+0x3c8` writer, `FUN_18092e0c0` meaning, the vf3 call path on link, the needle radii, render pass 4,
  and the "Pinned To" picker widget are [I] / not read.
- Terrain classes (vf53 SupportsTransformPin false) are not modelled in the browser.
- Multi-selection Properties shows no pin rows (only a single selected node does).
