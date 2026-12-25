# Paint tool (CToolPainting, tool id 11)

The vertex-paint tool of hammer.dll, for the browser port. The panel layout is in
`docs/data/tool_panels.json` → `tools.ToolPainting`; this file covers behaviour. Tags: [D] decompiled,
[I] inferred. Code addresses are the same in builds 20261112 and 20261124. The `hammer` Ghidra project
holds the 20261112 image, whose .rdata sits 0x20 lower than in 20261124 (e.g. the stroke default table
is at 0x181e00700 in 12 and 0x181e00720 in 24).

Contents:
1. **Brush**: the stroke, falloff, spacing, ScaleBrush, sampling, preview drawing.
2. **Commands and data**: flood/invert/remove/AO, channels, modes, the Multiblend panel, and the
   face-vertex streams that hold the paint.
3. **Material**: which paint modes a material offers, attribute names and hashes, how to read them
   from a vmat_c, and the visualisation options.

## Browser port notes

- Paint lives per face-vertex (corner) in four float4 streams: `VertexPaintTintColor`,
  `VertexPaintBlendParams`, `VertexPaintBlendParams1` and `VertexPaintDetailWeight` (x only). In the
  browser it sits in `PolyMesh.streams`, indexed by corner (face loops in order). A missing stream reads
  as the stroke default (0,0,0,0) / detail (1,0,0,0).
- **The streams follow the materials [D 2026-12-23, 20261112].** 0x1808ea6c0(mesh, remove) takes each material's vertex
  inputs (0x181440e20: m_vsInputSignature, 0xc4 bytes each, the semantic at +0x40) and compares them (V_stricmp) with the
  stream table 0x181769da0 (stride 0x38: VertexPaintTintColor, VertexPaintBlendParams, VertexPaintBlendParams1,
  PerVertexLighting, VertexPaintDetailWeight); only rows 0..2 count, so DetailWeight is never added or removed here. With
  `remove` the rows no material names go (RemoveExtraAttributeStream 0x1808e4440, their subdivision stream too), then each
  named one goes through AddExtraAttributeStream 0x1808b49a0(mesh, out, i, 0): missing, it comes in at the table default,
  and in a mesh with a level the bound subdivision stream gets default blocks. A material that does not load is the error
  material, which names none. Callers: the material refresh 0x1808eaac0 (`remove` 1, after the texture channel 1 rule of
  MESH_IMPORT.md §7), Remove Paint Data 0x180192e90 (0) and a reloaded material 0x18014bcd0 → 0x1808ea910 (0).
  0x1808eaac0 runs after a load (0x1809a2aa0), when a mesh is made or copied (0x1809accf0, 0x1809ace20, 0x1808b4080), in
  AssignMaterialToFaces 0x1808bb5a0, MergeMesh 0x1808e0750, CopyFaces 0x1808ca450, the overlay material (0x1808fb7d0), and
  in vf10 0x1808e2c30 at the end of the outermost operation when it removed a face (op+0xa8 > 0; the listener's vf5
  0x180ce2750 lists each). Everywhere the mode is mesh+0x3514 = 2 (ctor 0x1808b23f0): the load blocks.
  So painting a stream no material asks for holds only until the next of these.
  Port: `lib/mesh/material-refresh.ts` (the rule), `features/materials/material-inputs.ts` (the inputs from thumbsrv
  `/material` `inputSignature`; a map's materials are read before its nodes reach the store). Check: run with the real
  inputs over cache_zoo, train_zoo and smartprop_zoo as Hammer saved them, it changes none of the 4,028 meshes.
  [browser] For a material the asset server does not have there is no answer (the addon may only be missing there), so
  nothing is removed from a mesh that uses it; Hammer would take the error material's inputs. A mesh is not refreshed when a
  .vmat changes on disk (0x18014bcd0): the page is not told.
  Second check [D 2026-12-23]: a mesh with a whole-mesh override material (+0x34e8) is refreshed by that material alone
  (0x1808eaac0, 0x1809a1c00, 0x1809a2100); undo and redo refresh the meshes they put back (vf123 0x1809a1cc0 →
  0x1808b4080). 0x1808f2860 also calls the refresh, only from 0x1808ed7e0 for Dota tile containers.
  Left: (1) the two limits above (no answer for a missing material, no event for a changed .vmat); (2) Hammer's undo
  refreshes every marked node, the port those whose record changed them; (3) a material whose inputs arrive late
  refreshes the active session's meshes only; (4) the scratch meshes tools copy through 0x1808b4080 were not each
  compared with the port.
- Material attributes come from the thumbnail server's `GET /matinfo?path=…vmat` (tools/thumbsrv), read
  from the vmat_c's edit-info SearchableUserData.
- Paint elements (web/src/features/paint/paint-elements.ts) [D]: a target's corner is one element, a corner with a
  subdivision level l is (2^(l−1)+1)² (FUN_180d046f0), its patch grid row-major. vf12 (0x1808db0b0) gives a plain
  corner its position and corner normal (local normal stream through the node's 3×3 matrix, VectorNormalize), a
  subdivided corner its displaced grid (0x180d03d80) and patch normal grid (0x180cff740); vf14 (FUN_180195af0) the
  stream value or the patch attribute grid (0x180195ee0 → 0x180cfd710: stored samples, else lerped corners); vf15
  (SetFaceVertexStreamData 0x180cdc1d0) adds a missing stream at the table default (AddExtraAttributeStream
  0x1808b49a0 also adds the bound subdivision stream when the mesh has subdivision data, FUN_180d04a30), sets each
  corner from its first element, and, with the bound subdivision stream locked (0x1808e04d0), fills a subdivided
  corner's block when its size (FUN_180cc1490) matches. Brush, flood, invert, AO bake and the debug view all go
  through these.

## 1. Brush

Offsets are **tool-relative** (`tool+X`). Settings live at `tool+0x254`, so `settings+N = tool+0x254+N`.
Mode index `m = tool+0x258` (settings+0x4). Each mode has a brush block `B(m)`: m0 `tool+0x25c`, m1 `+0x2ac`,
m2 `+0x2fc`, m3 `+0x35c`, m4 `+0x3bc`, m5 `+0x404`. Inside a block: `+0 radius`, `+4 strength`, `+8 hardness`,
`+0xc..+0x20` noise (see below). Accessor: `FUN_18034faa0` returns `B(m)`. **m3 is an internal "secondary blend"
mode** with its own block (+0x35c) and its own vertex stream. It is never shown in the Paint Mode combo. [D]

Material paint info for the active material is at `tool+0x460` (a 0x20-byte struct, built by `FUN_1801935c0`) [D]:
`+0 kind` (0 none, 1 multiblend, 2 height-blend, -1 invalid), `+1 BGRA order` (VertexPaintUILayerOrderBGRA),
`+2 layer count`, `+3 height-blend layer mask` (bit i = `VertexPaintHeightBlend_Layer{i+1}`; -1 for non-height),
`+4 Color attr (0x643bc8aa)`, `+5 Alpha attr (0x405db7ef)`, `+6 attr 0x8e4d84a0` (name not recovered; changes Shift in Blend, see below),
`+7 Detail Density`, `+8/+0x10` extra-layer list (`{channel 3, "Wetness"}` when `VertexPaintUIPuddles` is set).

### Handlers and per-move flow
- **vf1 `0x18034f8a0` (hover, every update)** [D]: redraws, then if no ScaleBrush drag is active (`tool+0x1f8 == 0`) it calls
  `StrokeUpdate(tool, view, 0)` = `FUN_18034f160`.
- **Paint press `0x180350070`** [D]:
  1. Trace (below). Keep the paint targets whose node's world box (target vf 0x40 0x180195870 → 0x180865690, node +0x134; not the target's own corners) intersects the brush sphere (`FUN_180bfe810`: squared AABB-to-point distance `< max(R², FLT_MIN)`)
     **and** that pass `FUN_18034acd0` (the Limit To Active Material filter).
  2. Hover state `tool+0x17c`: 0 nothing hit, 1 hit but no paintable target, 2 hit a non-target candidate, 3 targets. Status text comes from `FUN_18034e810`
     ("Painting Tool: %s to paint", "...to sample vertex color", "Object not paintable - wrong/incompatible material", "...(Outside \"<limit>\" limit)" ...).
  3. If at least one target is found: open the undo record (below) and set `tool+0x1f4 = FLT_MAX` (the spacing accumulator).
     Build the stroke struct from the **last hover hit** (`tool+0x164` pos, `tool+0x170` normal), `R = B(m).radius`, `R²`,
     `backface = settings+0x1f4`, and the noise block. Then:
     - if SampleVertexColor (modifier 4) is held and `m < 2`: copy the sampled value `tool+0x204..0x213` (float4) into
       `settings+0x48` (m0, Color) or `settings+0x98` (m1; the alpha value is its `.w` = settings+0xa4), then refresh the UI. Nothing is painted.
     - otherwise `Dab(tool, stroke, targets, force=1)` = `FUN_18034f910`.
- **Paint drag `0x18034e7d0`** [D]: only when `m != -1` and no ScaleBrush drag is active. Calls `StrokeUpdate(tool, view, 1)`, whatever the press found: a stroke that starts off every target paints once it is over one, with no undo record of its own.
- The target list (tool+0x148) is **not** filtered by material: the traces run over all of it, and `FUN_18034acd0` is asked per use. A face of another material therefore stops the brush.
- **StrokeUpdate `FUN_18034f160(tool, view, bPaint)`** [D]: re-traces and re-selects targets as in the press. If the hit has targets it stores
  `tool+0x164/0x16c` pos, `tool+0x170/0x178` normal and sets `tool+0x160 = 1`. Otherwise it clears `tool+0x160`. Then:
  - `bPaint == 0` (hover / SampleVertexColor press): gather the brush-region vertices of every target into `tool+0x180` (values, stride 16),
    `tool+0x198` (positions, stride 12) and `tool+0x1b0` (normals), using `FUN_1801945f0` with a **gather radius `max(48, 1.5·R)`**
    and the same back-face test. If V is held and `m < 2`, the nearest gathered vertex to the hit (smallest squared distance) gives `tool+0x204` = that vertex's float4 value.
  - `bPaint == 1`: if V is held and `m < 2`, copy `tool+0x204` into the colour or alpha setting (live eyedropper while dragging). Otherwise `Dab(..., force=0)`.
- **End `0x1803506b0`** (shared by Paint and ScaleBrush) [D]: `tool+0x1f8 = 0`, then `FUN_180350750`, which sets `tool+0x1f4 = FLT_MAX`.
  For every per-stroke target it commits (`FUN_180358780`: final = base + delta, pushed through target vf 0x78 per touched stream), then frees the stroke targets.

### Tracing
- Normal trace (`settings+0x1f6` off) `FUN_18034e1c0` [D]: `view->vf0x68(cursor, hits, 0, 1, 0)` returns hit records (stride 0xd0).
  It walks the hits **in order** and returns the first one that belongs to a paint target (`target->vf0x38(hitId)`, CPaintTargetMesh 0x180195440: record kind 2, same object and mesh, and the hit face's material slot = the target's slot +0x180), with pos = hit+0x18 and normal = hit+0x24.
  Port: `tracePaint` walks the view's hit list (`ViewCtl.traces`, the drawn triangles, subdivided surfaces included) the same way.
  **Hits on non-target objects are skipped, so the brush traces through them.** While nothing has matched, the hit is also checked against the candidate list `tool+0x130` (stride 0x48) to report "not paintable".
- Trace Against Bounding Box (`settings+0x1f6`, `tool+0x44a`) `FUN_18034dca0` [D]: builds a ray from the cursor (`view->vf0x40`) and tests each target's bounds (`FUN_18034d950(target+0x78, ...)`).
  `target+0x78` is the map node: its local box (+0x14c, 0x180864df0) in its frame (vf 0xa0), t = 0x180939810 (−1 on a miss), so a turned mesh is hit on its own turned box. Port: `target-boxes.ts`.
  The nearest `t >= 0` wins and supplies the box hit position and normal. If no target is hit, candidate OBBs are tested only for the status state.
- Back-Facing Surfaces (`settings+0x1f4`, `tool+0x448`) does not reach the trace call. It only changes the per-vertex normal test [D].

### Which vertices
- The targets come from `RebuildPaintTargets 0x18034ae00` [D]:
  - **Everything (0)**: all world candidates that match the material filter.
  - **Selected Objects (1)**: a candidate is kept only if it is selected (`FUN_1808a0150`) or `FUN_180866d90(obj)` [D] (2026-12-11; was [I]): 0x180866d90 = `node+0x1f0 != 0`, the node's selection state;
    selecting a node writes the state down its whole subtree (0x18086bf10 → 0x18086bf80 sets +0x1f0 and recurses into
    the children), so a node inside a selected group or entity passes. Port: targets.ts `inSelectedObjects` (test
    targets.test.ts).
  - **Models and smart props** (`CPaintTargetModel`, `CPaintTargetSmartProp`): only in modes 0 and 1 (§"Models and smart props").
  - **Meshes**: the target gets a vertex subset:
    - modes 0/1: every vertex (`mesh+0x50`);
    - Faces (2): the vertices of the selected faces (selection set 5);
    - Edges (3): `GetVerticesOfEdges` on the selected edges (set 4);
    - Vertices (4): the selected vertices (set 3).
  - A mesh with an empty subset gets no target.
- Per dab, a vertex of a target is affected iff [D]:
```
|v.pos - hit|² < R²                                   // 3D sphere in world units, not projected
&& (backfacing || dot(hitNormal, v.normal) > 0)
```

### Falloff and application (`FUN_180357f40` per target, `FUN_180354020` per vertex) [D]
```
h  = clamp(brush.hardness, 0, 1)
t  = min(|v.pos - hit| / R, 1)
n  = noise(v.pos, hit)                 // 1.0 unless noise type == 1
w  = pow((1 - t) * n, 1 - h)           // h = 1 -> w = 1 over the whole sphere
s  = strength * pressure * w           // pressure = FUN_181314b10(InputBindMgr+0x14c): pen pressure while down, else 1.0 [D]
cur = base[i] + delta[i]               // base = stream at stroke start (or per-mode default), delta accumulated this stroke

if (effMode != 4) {                    // lerp toward target, once per dab
    v = cur + s * (target - cur) * mask          // component-wise
} else {                               // Height Offset: additive
    v = cur + s * mask                           // s < 0 when Erase
    if (!allLayersEnabled && allowLowering && strength > 0) {
        m = min(v.x,v.y,v.z,v.w);  v -= m;
        e = max(0, max(v.x,v.y,v.z,v.w) - 1);  u = v - e;
        lift = 0; for each c: if (u.c < 0 && v.c > 0) lift = max(lift, -u.c);
        v = u + lift;
    }
    v = clamp(v, 0, 1)
}
v = max(v, floor)                                // per component
v.c = writeEnable.c ? v.c : base.c               // per component
delta[i] = v - base[i]
```
- **Spacing** (`FUN_18034f910`) [D]:
```
acc += |hit - lastHit|; lastHit = hit
if (force || acc > 8.0) { dab at hit; acc = 0 }
```
  - Spacing is 8 world units of hit-point travel. There is no interpolation between dabs and no time rate.
  - The press sets `acc = FLT_MAX` and `force = 1`, so the first dab is immediate.
  - The strength is applied once per dab, as a lerp factor (or as an additive step for Height Offset).
- **Noise** (`FUN_180353f00`) [D for the maths; field names inferred from panel order]. The noise block is at `B(m)+0xc`:
  `+0 type`, `+4 seed (int)`, `+8 octaves (int)`, `+0xc scale`, `+0x10 intensity`, `+0x14 brush-relative byte`.
```
p = brushRelative ? v.pos - hit : v.pos
f = fbm3(p.x*scale + seed*-194, p.y*scale + seed*24, p.z*scale + seed*-43, octaves)   // FUN_180c05100 (20261112)
n = powf(clamp((|f| - 0) / 0.75, 0, 1) + 0, intensity)
```
  - **fbm3** `FUN_180c05100` [D] (20261124: `0x180c050f0`), float32: `sum = noise3(x, y, z); norm = 1; amp = 0.5; fr = 2`, then
    `octaves − 1` times (none when octaves ≤ 1): `sum += noise3(x·fr, y·fr, z·fr)·amp; norm += amp; amp *= 0.5; x += 102.23; fr += fr`.
    Only x is shifted, after the octave is sampled. The result is `(sum / norm + 1)·0.5`.
  - **noise3** `FUN_180c07c00` [D] (20261124: `0x180c07bf0`): gradient noise over the integer lattice, SSE in two groups of four corners.
    - fade `f³·((6f − 15)·f + 10)`;
    - cell key `((iz << 10) + iy << 10) + ix`, plus 0, 1, 1024, 1025 for the z0 corners and the same + 1<<20 for the z1 corners;
    - hash `h = (k·1285434705) & 0x7fffffff; h = ((h >> 17 | h << 15)·461845907) & 0x7fffffff; h = ((h >> 19 | h << 13) & 0x7fffffff)·78818869; g = (h >> 16 ^ h) & 15`;
    - gradient: Perlin's improved table, `u = g < 8 ? x : y`, `v = g < 4 ? y : (g == 12 || g == 14 ? x : z)`, negated by bits 0 / 1, `u + v`;
    - weights `(1 − fu | fu)·(1 − fv | fv)·(1 − fw | fw)` per corner, summed `((c2 + c3) + (c0 + c1))` per group, `z1 + z0`;
    - the corner offset and weight tables at `0x18251cf00..0x18251d040` are .bss, filled by static initializers `0x180058b20..0x180058c60`.
  - Port: `web/src/features/paint/noise.ts`. `noise.test.ts` checks it bit for bit against the binary's own fbm3 and noise3, run in an x86 emulator (unicorn).


- **Pressure** [D]. The dab (`FUN_18034f910`) multiplies the brush strength once per dab by `FUN_181314b10(GetInputBindManager() + 0x14c)`.
  - That is CQInputBindManager's tablet state. Its event filter `0x1813134f0` (jump table: QEvent 87 / 92 / 93 = TabletMove / Press / Release) calls `0x181314b30` and does not consume the event.
  - Press sets +0x14c `active` = 1 and Release clears it. A press, or a move while active, stores +0x150 = (float) QTabletEvent pressure (+0x58), +0x154 = pointerType == Eraser (+0x44), and +0x158 / +0x15c = xTilt / yTilt (+0x48 / +0x4c).
  - `FUN_181314b10` returns +0x150 while active, otherwise 1.0. A mouse stroke gets 1.0.
  - The displacement paint (`0x1802ebf30`) and "Paint Blending" (`0x1803004a0`) read it too.
  - Port: `web/src/lib/keybind/tablet.ts`. The pen pointer events stand for the tablet events, fed in from `app/hooks/use-keyboard.ts` in the capture phase.

### Per-mode brush parameters (`FUN_180350cf0`, target from `FUN_18034fe20`) [D]
`effMode = m`, except: `m == 2` with Shift held and `info+6 == 0` gives `effMode = 3` (the secondary blend stream).
Only the stream and the target / mask columns follow `effMode`: radius, strength, hardness, noise, AO and the channel bytes come from `B(m)`, the Blend block (`tool+0x33c` for the secondary channels).

| effMode | target (normal) | target (Erase = Ctrl) | mask | floor | write enable |
|---|---|---|---|---|---|
| 0 Color | `settings+0x48` RGBA float4 | (1,1,1,1) | (1,1,1,0) | (0,0,0, alphaAttr ? 1/255 : 1) | all |
| 1 Alpha | `settings+0x98` float4 (value at .w = settings+0xa4) | (1,1,1,1) | (0,0,0,1) | same as Color | all |
| 2 Blend | `Σ comp(i) · slider[i]/255` over present channels i=1..4 | (0,0,0,0) | primary-enabled channels (1.0 each) | 0 | all |
| 2 Blend + Shift, `info+6` set | (0,0,0,1) | (0,0,0,0) | (0,0,0,1) | 0 | all |
| 3 Secondary (Blend + Shift) | secondary-enabled channels as 1.0 | (0,0,0,0) | secondary-enabled channels | 0 | all |
| 4 Height Offset | (1,1,1,1) (unused) | strength *= -1 | layer i<count: `settings+0x1a9+i ? 1 : 0` | 0 | bit i of `info+3` |
| 5 Detail Density | (`settings+0x1f0`, 0,0,0) | (0,0,0,0) | (1,0,0,0) | 0 | all |

- **Channel mapping** for Blend (`FUN_18034fb10/fc60/fd40`): channel i (1..4) maps to a component.
  - Normal order: ch1→x, ch2→y, ch3→z, ch4→w.
  - BGRA order (`info+1`): ch1→z, ch2→y, ch3→x, ch4→w.
  - Channel 0 (the base layer) has no component: painting toward 0 restores it.
- **Blend fields**:
  - Slider ints: `B(2)+0x40+i*4` (i=1..4; m3 uses `B(3)+0x40`).
  - Primary enable bytes: `B+0x55+(i-1)`. Secondary enable bytes: `B+0x5a+(i-1)`.
  - A channel counts as present when `i < layerCount` or it is in the extra-layer list (Wetness = 3).
- **The blend weights are not renormalised.** Each component is lerped and floored independently [D]. The only renormalisation is in Height Offset.
- **Height Offset**:
  - `allLayersEnabled` = every mask entry in `[0, layerCount)` is non-zero.
  - `allowLowering` = `settings+0x1a8`.
  - Write enables come from the material's `VertexPaintHeightBlend_Layer%i` bits, so a layer without that flag never changes.
    The bits come from 0x18034ae00, which asks only the layers there are:
    ```
    uVar25 = 0; if (iVar7 < 1) goto …;                     // iVar7 = VertexPaintLayerCount, 1..4
    do { … "VertexPaintHeightBlend_Layer%i", uVar2 + 1 …   // uVar2 from 0; cVar3 = 1 when the attribute is missing
         if (cVar3 != 0) { uVar25 = uVar25 & 0xff | 1 << (uVar2 & 0x1f); … }
    } while ((int)(uVar2 + 1) < iVar7);
    ```
    (`bts esi, r14d` at 0x18034b1d0, `cmp r14d, r12d; jl` at 0x18034b1dc): no bit at or above the layer count is ever set,
    so three layers with layer 2 off give 0b101 (`paintinfo.test.ts`), not 0b1101.
- **Arithmetic** [D]: the hover's boxes (0x18034d950), corners, sphere test (0x180bfe810) and gather (0x1801945f0), the dab, the flood, Invert and the AO bake work in float32, each step rounded, with tier0's `V_powf`
  (IAT 0x18169d7d8). The lerp of 0x180354020 is `((s·(target − c) + c) − c)·mask + c` with `s = strength·w`, the flood's
  (0x1803581f0) `(target − c)·(strength·mask) + c`; both store `delta = v − base` and the commit adds it back. The sphere test
  sums dy² + dx² + dz², the distance dy² + dz² + dx². `tools/re/paint/dab_emu.py` runs both functions of the dll in unicorn;
  `dab-vectors.test.ts` compares bit for bit (48 cases, noise and Height Offset included).
- The struct also carries constants that the apply path does not read: `+0x4c=1`, `+0x50=0.03`, `+0x54=2.0`, `+0x58=1` [D, purpose unknown].
- Stream data: each per-stroke target (`FUN_180357be0`) keeps 6 per-mode arrays, `base` at `+0x90+m*0x18` and `delta` at `+0x120+m*0x18` (float4 per vertex).
  `base` comes from the target's existing stream (`vf0x68/0x70`). With no stream it takes the .rdata default `{0,0,0,0}` for m0..m4 and `{1,0,0,0}` for m5 (20261124 `0x181e00720`).
  What `vf0x78` stores [D] (2026-12-10, build 20261112): for a mesh (CPaintTargetMesh vtable 0x181e009d0 slot 15,
  0x1801956e0) the mode picks the extra stream {0,0,1,2,1,4} (Tint, Tint, BlendParams, BlendParams1, BlendParams,
  DetailWeight); a missing stream is added (AddExtraAttributeStream, default from table 0x181769da0: Tint (1,1,1,1),
  BlendParams / BlendParams1 0, DetailWeight 1); then undo MarkElement and `SetFaceVertexStreamData` 0x180cdc1d0
  (stride arg 0x180ce3d40(3) = 4) copies, per element, the stream type's component count of raw 32-bit words
  (0x180ce3d40: table 0x181817e48 = {1, 2, 3, 4, 1}; the stream type is dword 6 of the 0x181769da0 row: 3 for
  Tint / BlendParams / BlendParams1 / PerVertexLighting, 0 for DetailWeight). **No quantisation**: the float32
  values are stored as they are, and DetailWeight keeps only x. Then node vf 0x760(1). A model target
  (CPaintTargetModel slot 15, 0x1801976f0) refuses mode 3 and hands the float4 data to 0x1807edf30
  (§"Models and smart props"). Port changed: `writeElements` (features/paint/paint-elements.ts)
  stores `storedValue` = Math.fround of each component, DetailWeight [x, 0, 0, 0]; test in paint-elements.test.ts.
  Cost (node, 25 runs, one write of all 16384 corners of a 64×64-quad mesh): median 1.45 → 1.08 ms, p95 2.77 →
  2.27 ms (within noise; the rounding replaces the old array spread).

### Limit To Active Material (`settings+0x1f8`, `tool+0x44c`) [D]
`FUN_18034acd0` → `FUN_180193b30(targetMat, activeMat, on ? 1 : 2, m)`. It filters per paint target, not per vertex:
- No active material: every target passes.
- **On**: the target's material must equal the active material.
- **Off**: the material paint info must agree for the current mode:
  - Color: `+4` is equal;
  - Alpha: `+5` is equal;
  - Blend, Secondary or Height: `+0` (kind) is equal;
  - Detail Density: `+7` is equal.

### Remap Blend Data and the Remap Vertex Data dialog [D]
Port: `web/src/features/remap-blend-data/`. Addresses are hammer.dll 20261112.

- **Gate.** CS2 offers it. Feature mask 2 (0x180848100) gates only CreateTestNode (0x18014ab79). The menu entry "Remap Blend Data" is
  made without a condition (0x1801d52bc) and is on while a document is open (0x1801d5653).
- **Snapshots.** The root's `m_ReferencedMeshSnapshots` keeps, per painted model mesh ("<model>:<mesh>"), each draw's material, positions,
  normals, texcoords and a hash. The hash is MurmurHash2 (seed 0x31415926) of the draw's CPU vertex records (0x48 bytes each, meshsystem.dll
  20261124 0x18002af80; `lib/vmdl/draw-records.ts`). An entity is synced when its model or paint is set (0x180a1dde0): another number of
  draws or another hash makes the snapshot outdated (0x180a1d590). Paint without a snapshot makes one; one nobody uses goes (0x180a1d880).
- **Message** after a load: 0x180134100. The Blending Painting panel's first group is 0x1802984a0 / 0x180352db0, Ignore 0x18029a390.
- **Cmd_RemapBlendData** 0x180148200 queues the outdated maps (the session's own and its prefab maps); 0x180148360 opens the last one for
  editing and shows the dialog, again each time the dialog hides. None: "Map does not contain any blend data that needs to be remapped."
- **Dialog** (ctor 0x1802386b0, list 0x18023bb80, slots 0x18007ceb0). Selecting an item writes zeros to its draw (0x18023b4d0 → 0x1802b8e50)
  and selects the entity. Heuristic (0x1802b9480), By Index (0x18023d850) and Flood Fill (0x18023d9a0) fill it, apply it and take the item off
  the list (0x18023c730); Commit does so with the values it has. All of it is the undo record "Vertex Data Remap".
  The sliders start at 99, not 500: the ctor sets the value while the maximum is still Qt's 99.
- **Not ported on purpose:** after the last item of a snapshot, 0x180a1c910 tells the dialog (EventMeshSnapshotUpdated_t → 0x18023cba0), which
  selects the still selected item again and so writes zeros over the paint just moved. The port keeps the paint.
- **Browser parts:** the meshes come from thumbsrv `/model?raw=1` (packed normals and texcoord sets as stored) and are hashed in a worker.
  Entities whose model cannot be read are left alone, and nothing is said or written about them.
- **Valve's zoo maps come out as stale [D, data 2026-12-25].** ancient_zoo, train_zoo and cache_zoo hold 1,704 draw snapshots; none has the
  hash of its current model, though 945 have exactly its positions, normals and texcoords. The hash is of what 0x18002af80 writes today: read
  again, its record is position +0, normal +0xc, tangent +0x18, texcoord +0x28, COLOR +0x30, second texcoord +0x40, as `draw-records.ts` builds
  it. An older Hammer wrote these files: 587 of the snapshots hold the positions a second time as `m_Normals`, which 0x180a1c670 cannot write
  (it copies +0 and +0xc of each row). Their hashes were made another way: on the smallest draws no order or choice of these fields (3,837
  layouts, by first use, vertex number or index; any seed) gives them. So 0x180a1d590 finds another hash and Hammer calls them outdated too.

### Undo [D]
- On the press, only when the brush covers at least one target: `UndoRecordStateWithDesc(GetActiveUndoHistory(), doc, "Vertex Painting", 0)`.
- That call snapshots the state before any edit and opens a group if idle (see APP.md). The end handler has no explicit undo call; the stroke's edits land in that one record.
- A V-held press (eyedropper) also opens the record.

### ScaleBrush (MMB) [D]
- **Press `0x180350600`**: `tool+0x1fc = mouse xy`, `tool+0x1f8 = 1` (this also suppresses hover and Paint drag).
- **Drag `0x18034e4c0`** (named CmdRelease_ScaleBrush in Ghidra; bound to the drag slot 0xc0). Per move:
```
dx = trunc(cur.x - last.x);  dyUp = trunc(last.y - cur.y);  last = cur
if (!AdjustHardness held) {
    if (|cur.x-last.x| > 2*|cur.y-last.y|) radius   = max(0, radius + dx*0.25)          // no upper clamp
    else if (2*|cur.x-last.x| < |cur.y-last.y|) strength = clamp(strength + dyUp*0.002, 0, 1)
    // otherwise nothing changes
} else hardness = clamp(hardness + dx*0.002, 0, 1)    // horizontal only, no axis test
```
  It then refreshes the panel (`FUN_180299da0`) and redraws. The result is per mode, applied to `B(m)`.
- **End** `0x1803506b0`: the same end handler as Paint.

### SampleVertexColor (V, modifier 4) [D]
- The press or Cb6 `0x180350c40` runs only when `m < 2`: `StrokeUpdate(tool, view, 0)` then a redraw.
- Holding V turns the hover gather into an eyedropper (the nearest vertex within `max(48, 1.5R)` goes into `tool+0x204`). LMB press or drag then copies it into the setting.

### Rendering (`CToolPainting` render vf `0x18034c4c0`, `this = tool+0x10`) [D]
- **Not drawn** with no paint mode (`m == -1`).
- **Screen pass (layer 4)**, only while V is held and `m < 2`:
  - Anchor: the screen position of the hit, offset by (-20, +36).
  - A 30×30 filled square in the sampled colour (alpha 255), then a 32×32 outline in opaque black.
  - Text at (x, y+36) in white: `"%d, %d, %d"` (RGB ×255) or, in Alpha mode, `"%d"` (alpha ×255).
- **3D pass (layer 5)**, when hit is valid (`tool+0x160`) or a ScaleBrush drag is active:
  - `s = FUN_1806b79f0(view, hammer_gizmo_axis_length, hit)` [D]: the world size of that many Hammer pixels (ConVar object `0x1824c2040`, value at `[0x1824c2048]+0x58`, 80) at the hit.
    - The chain is `0x1806b95d0`: `unitsPerPx(hit) · clamp(px, 10, 400)`, where `unitsPerPx` is `0x1806b9760`.
    - Port: `worldSizeOfPx` in `web/src/features/viewport/gizmo-screen.ts`.
  - `tip = hit + normal * lerp(0.75s, 2s, strength)`.
  - Colour = brush target colour (`FUN_18034fe20(effMode)`), each channel `clamp((int)(c*255), 0, 255)`.
  - Non-height modes: a line hit→tip, then a sphere at the tip (`FUN_181419250`: centre, radius `0.05s`, 12 segments; the same primitive draws the 12×12 transform-pin balls and the path-node spheres) [D].
  - Height Offset: an arrow.
    - Raise: cylinder hit→mid (radius 0.05s), then cone mid→tip (radius 0.25s), green (0,1,0,0).
    - Erase: reversed (tip→mid cylinder, cone mid→hit), red (1,0,0,0).
    - The alpha byte of both colours is 0.
    - Drawn in render mode 0xb (`PushRenderMode 0x18141e850(0xb)` before the arrow). The render-mode table at 0x181a3e230 gives mode 0xb flags 0. The state builder `0x181440ce0` turns flag bits into an index into precreated render states. Those are built by `0x181440eb0`, one per combination of shader combos, named by their MakeStringToken hashes (MurmurHash2 of the lower-case name, seed 0x31415926):
      - 4 = `D_SHADED` (0x575dfe74);
      - 8 = `D_NO_CULLING` (0x8d5cc9cc);
      - 0x10 = `D_NO_ZTEST` (0xdc45dbb1);
      - 0x20 = `D_DEPTH_BIAS` (0xba10277b);
      - 0x40 = token 0x0f870c38 (only reached by wireframe modes).
      So the arrow is unlit, depth-tested against the scene, and back faces are culled [D]. Every triangle below winds counter-clockwise seen from outside.
    - Cylinder `0x181414700(ctx, p0, p1, 0.05s, 12, caps 1, colour, shade 1, mode 0)` [D]:
      - The axis is normalized, then the basis `0x180bf5770` is built (axis normalized again; r = X, or Y when |r·f| > 0.999; u = f × r; r = u × f; both normalized).
      - Ring k (angle accumulated by 2π/12 in float) sits at `(u·cos + r·sin)·radius` around p0 and around p1.
      - Side quad i → i+1 is the triangles (a0[i], a1[i], a0[i+1]) and (a1[i], a1[i+1], a0[i+1]).
      - With shade, a face's colour is colour × `FUN_18141e270` of its normal. The normal is cross(v2 − v0, v1 − v0), normalized, as in `0x18141e3e0`; each byte is cvttss2si, alpha kept. The vertices at index i take the previous face's colour and those at i+1 take the face's own; the first face's "previous" is the closing face (11 → 0), which is drawn last.
      - Caps are fans (a0[0], a0[k], a0[k+1]) shaded by −axis, then (a1[k+1], a1[k], a1[0]) shaded by +axis.
    - Cone `0x181413f60(ctx, mid, tip, 0.25s, 12, capColour, sideColour, cap 1, mode 0)` [D]:
      - The same ring is built around the base.
      - The sides (ring[i], apex, ring[i+1]) are unshaded: the ring vertices take capColour and the apex takes sideColour. Both are the tool colour here (`local_358` and `local_res20` are packed from the same float4).
      - With cap == 1, a fan (ring[0], ring[k], ring[k+1]) is drawn in capColour × the shade of its normal.
    - Arithmetic: float32. `mid = hit·0.5 + tip·0.5`. Port: `web/src/features/paint/height-arrow.ts`, drawn by `PaintOverlay.tsx` from one persistent geometry.
  - **Brush circle**: in the plane of the hit normal (`FUN_180bf5770` basis; the points lie in the plane through the hit, no offset along the normal), line width 4, radius `R`, 48 segments, in the brush colour (0x18034fe20 of the effective mode: the target, but in Height Offset (0, 1, 0, 0), or (1, 0, 0, 0) with Erase; the dab's own (1, 1, 1, 1) is set by 0x180350cf0 only).
  - **Hardness circle** (only if `h < 1`): radius `R * pow(0.5, 1 - h)`, 48 segments, default width.
- **Show Verts** (`settings+0x1f5`) [D]:
  - Drawn when `(hitValid && ShowVerts && !DebugMode(settings+0x1f9)) || V held`.
  - One 3-pixel point per gathered vertex (`tool+0x1a0` positions), colour `0xFF<<24 | B<<16 | G<<8 | R`, each byte (int)(value·255) & 0xff: wrapped, not clamped (alpha byte 255). Port: `vert-colors.ts` vertColors.
  - In effective mode 3 the point is grey: `((y·m1 + x·m0) + z·m2) + w·m3` with the selected secondary channels (0x18034fd40).
- **ScaleBrush text**, at hit screen +(4, 4) and +(4, 18): `"Radius: %.0f"` and `"Strength: %.2f"`. With AdjustHardness held: `"Hardness: %.2f"` at +(4, 4).
- The 0x18 overlays at `tool+0x220..0x223` (bounds boxes, mesh overlays) were not settled.

### Not settled
- The name of material attr `0x8e4d84a0` (`info+6`). When it is set, Shift in Blend paints `.w` toward 1 instead of the secondary stream.
- What the trace vf 0x68 does with back faces.
- How the float4 streams are quantised and stored per target type (`vf0x78`), and which vertex stream each mode maps to.
- (settled 2026-12-11) What `FUN_180866d90` passes in Selected Objects: the node's selection state (+0x1f0), set on the
  selected node's whole subtree (§1 targets).


## Models and smart props [D]

Port: `features/paint/model-targets.ts`, `model-elements.ts`, `target-data.ts`; `lib/vmap/entity-paint.ts`, `element-paint.ts`. Tests: `model-paint.test.ts`, `entity-paint.test.ts`.

- **Which nodes [D 2026-12-24].** The walk 0x180860620 starts at the world being edited (0x180885640: the topmost open prefab's, else the document's; an open instance or deformer has none of its own) with flag 1 alone: the worlds nested in it are skipped, and nothing asks whether a node shows (flag 0x20 would test +0x370). So hidden nodes of every kind (force-hidden, quick-hidden, hidden by a set or a filter) are targets, count in the prompt 0x180351110, are met by Trace Against Bounding Box (0x18034dca0) and lose their paint with Remove, which goes over the same records (tool+0x130). Only the trace over the view's hits (0x18034e1c0) passes them by: what is not drawn is not hit. Port: `instances/current-world.ts`, `targets.ts`, `flood.ts`; before, the port left hidden nodes out and, with a prefab open, took the nodes around it too. [browser] A hidden node's model is asked for by the targets, and a command waits for it (`when-known.ts`).
- **Flag 0x200 [D 2026-12-24].** 0x1801967b0 (0x181435dc0) gives no record when the instance of the entity's first model helper lacks flag 0x200. The flags are written once, when the instance is made (0x181435dd0 ← 0x180983250 ← 0x1807e9ed0), from the FGD line's parser 0x1807e9920: 0x200 = the helper block's `extra_vertex_data`, 4 (`static`) = the block's `static` or the argument (read only without `fixedbounds` / `nobounds`). Hiding (vf193 0x180854990) does not touch them. In CS2's FGD only prop_static has `model { static = true extra_vertex_data = true }`, so no other model is a target, and none draws its `extra_vertex_data` (0x180983070). A smart prop has no such test. Port: `models/model-helper-flags.ts`.
- **Candidates.** 0x1801967b0: an entity whose model helper has the flag gives a record per mesh of its model (every LOD, every body group) and draw; 0x180197b30: a smart prop's primary instance (0x1809ce000) the same per part. The material is the override, else the draw's through the material group (0x1807e7d60); a part's goes through its group and override set. A material without paint kind, colour or alpha (0x1801935c0) gives no record.
- **Hit** (vf 0x38: 0x180197350, 0x180198010): node, material, mesh, draw, and the part. **Box** (vf 0x40): the helper's origin + world box (0x1807e9660), a part's model bounds with the point 0 through its matrix (0x1809e0800). A model helper's box holds its pose (MAP_PARTICLES_ANIMATION.md §2.6).
- **Elements** (vf 0x60, 0x180196b50): the draw's rows by vertex number (0x1810b9370), a playing model's skinned positions, through the node's matrix with its scales (a part: 0x1813aa9d0), normals normalised; then the deformer's lattice.
- **Values** (vf 0x70): the stored rows, else 0x180196ff0: COLOR for Color / Alpha, the model's VertexPaintBlendParams / …1 (found by the vertex field's shader semantic, 0x1810b92d0) for the blends, 1 for Detail Density; zeros without a stream.
- **Write** (vf 0x78): never VertexPaintBlendParams1. An entity: `extra_vertex_data` (0x1807edf30, only with the draw's row count), after 0x1807ecea0 dropped the elements of meshes the model has not and, unless the helper is `static`, those with PerVertexLighting alone. A part: `elementVertexData` under its element path and model (0x1809d6040, .vmdl only); the parts are not evaluated again (+0x818 bit 8).
- **Remove** (0x180192e90): VertexPaintBlendParams of the record's draw only (0x1807ec4e0, 0x1809d5660); what is left empty goes too, up to the attribute. A save removes what the paint lost (`syncExtraVertexData`); before, removed paint stayed in the file.
- **Bake Ambient Occlusion**, trace mode 0: a model's environment is its helper's (0x180197a60), a part has none (0x180070e00).
- [browser] The vertices come from thumbsrv `/model?raw=1`; hover asks for them, a command waits for them (`when-known.ts`). It fetches a model only when one of its LOD 0 draws passes the material filter.

## 2. Commands and data

Tags: [D] read in a decompile/disassembly, [I] inferred.

**Build note.** The Ghidra `hammer` project on :8081 holds the **20261112** image, not 20261124.
Ghidra's bytes at 0x181e00700 match `hammer_20261112.dll`, and RemoveExtraAttributeStream is at 0x1808e4440 in Ghidra but 0x1808e4430 in 20261124.
Every CToolPainting/CQToolPaintingUI_* function cited below starts with the same bytes in both builds, so the code addresses hold for both.
Data addresses that differ are given as `12:`/`24:`.

#### 0. Shared machinery

**Tool fields** (tool = CToolPainting*, settings = tool+0x254)

| tool+ | settings+ | meaning |
|---|---|---|
| 0x130/0x138 | – | candidate list: 0x48-byte records, one per paintable thing in the world (see §3) |
| 0x148/0x150 | – | paint targets: CPaintTarget* vector, rebuilt by RebuildPaintTargets |
| 0x218 | – | CQPaintToolUI* (null while no panel) |
| 0x254 | 0x0 | limit mode 0 Everything, 1 Selected Objects, 2 Faces, 3 Edges, 4 Vertices |
| 0x258 | 0x4 | paint mode 0 Color, 1 Alpha, 2 Blend, (3 secondary blend, never stored), 4 Height Offset, 5 Detail Density; -1 none |
| 0x25c / 0x2ac / 0x2fc / 0x35c / 0x3bc / 0x404 | 0x8 / 0x58 / 0xa8 / 0x108 / 0x168 / 0x1b0 | per-mode brush blocks for modes 0..5 |
| 0x29c..0x2a8 | 0x48 | Color RGBA |
| 0x2ec..0x2f8 | 0x98..0xa4 | Alpha value float4; only .w (settings+0xa4) matters |
| 0x444 | 0x1f0 | Detail Density value |
| 0x44b | 0x1f7 | Highlight Paintable Selection |
| 0x44c | 0x1f8 | Limit To Active Material |
| 0x458 | 0x204 | active material ref (copied from g_pHammerApp+0x290) |
| 0x460.. | 0x20c.. | active material paint info (struct below) |
| 0x4a0 | – | per-material saved state map, keyed by material name, 0x120-byte entries |

**Brush block layout** (offsets inside a per-mode block) [D]: +0 radius, +4 strength, +8 hardness, +0xc noise type, +0x10 seed, +0x14 octaves, +0x18 scale, +0x1c intensity, +0x20 brush relative, +0x24.. AO block (+0x24 trace mode, +0x28 sqrt samples, +0x2c / +0x30 / +0x34 see BakeAO, +0x3c auto ground plane).
- Blend blocks (mode 2 at tool+0x2fc, mode 3 at tool+0x35c) also hold the channel state at +0x40 [D] (OnMultichannelSettingsChanged 0x18029f140):
  - +0x40 `int value[5]`: the 0..255 sliders;
  - +0x54 `bool enabled[5]`: the checkboxes;
  - +0x59 `bool selected[5]`: the highlighted preview.
- Height block (tool+0x3bc): +0x40 (tool+0x3fc) Allow lowering heights; +0x41..0x44 (tool+0x3fd..) layer 1..4 enabled.

**Material paint info** (`FUN_1801935c0`, 0x20 bytes + vector; copied to tool+0x460 by RebuildPaintTargets via 0x180349d60) [D]:
- [0] blend kind: 0 none, 1 multiblend, 2 height-blend, -1 invalid.
  - Kind 1: `VertexPaintHeightBlend` (0x5ab80161) unset, and at most one of `VertexPaintUI2..5Layer`==1; that one gives layer count 2..5. Kind stays 0 if none is set.
  - Kind 2: `VertexPaintHeightBlend` set; `VertexPaintLayerCount` must be 1..4, else -1.
  - Two or more `UI<N>Layer`==1 give -1.
- [1] `VertexPaintUILayerOrderBGRA`.
- [2] layer count (default 1).
- [3] height-blend layer mask: bit i = `VertexPaintHeightBlend_Layer<i+1>` (default 1).
- [4] color (int attr 0x643bc8aa), [5] alpha (0x405db7ef), [6] unknown bool attr 0x8e4d84a0 (tool+0x466, see Blend/Shift), [7] detail density (0x1814af270).
- +8 extra layers vector {int index, CUtlString name}. Attr 0x27952524 adds {3, "Wetness"} and forces kind 1 if it was 0.
- No active vmat: info = 0xff000000 / zero flags and **the target list is left empty** (RebuildPaintTargets returns early) [D].

**Modifiers** read by `FUN_1813069d0(tool, n)` (input bind manager): 1 = PaintSecondaryBlend (Shift), 2 = Erase (Ctrl), 3 = AdjustHardness (Shift), 4 = SampleVertexColor (V). The index→command mapping is from bindings.json "modifier" [D]; 0x1813069d0 is "modifier n held" [D 2026-12-23]: 0x18130fcc0 looks through the bind manager's active commands (+0xa0 / +0xa8) for one of this tool whose command +0x24 is n and whose state (+0x44) is not 0, 2, 3 or 4 (0x181306930). A press makes state 1, a drag past 3 or 5 pixels 5 (OnMouseMove 0x181306560); the per-frame update vf2 0x181310ca0 turns 5 into 6, and 7 ("EXEC-HELD") once the hold time +0x3c has passed; the release writes 2, 3 or 4 (0x181306db0, 0x18130d2f0).

**Brush parameter struct** built by `FUN_180350cf0(tool, out)` [D]. Offsets in `out`:
- **+0x38 effective mode** = settings mode, except mode 2 with Shift held and info[6]==0 becomes **3**.
- **+0x00 value float4** (`FUN_18034fe20(tool,&v,effMode)`):
  - 0 Color: Color RGBA; Ctrl → (1,1,1,1).
  - 1 Alpha: tool+0x2ec float4; Ctrl → (1,1,1,1).
  - 5 Detail: (value,0,0,0); Ctrl → 0.
  - 4 Height: overwritten to (1,1,1,1) later.
  - 2/3 Blend, no modifier: Σ over channel l = 1..4 that are real layers (l < count, or an extra-layer index) of onehot(l)·value[l]/255 (`FUN_18034fb10`). Channel 0 has no component.
  - Shift (no Ctrl): info[6] → (0,0,0,1); else Σ onehot(l) over `selected[l]` (`FUN_18034fd40`, reads block+0x59+l).
  - Ctrl: 0.
- **channel → component** [D] (fb10/fc60/fd40, also the preview colours in SetMaterial 0x18029e4c0):
  - RGBA order: ch1→x(R), ch2→y(G), ch3→z(B), ch4→w(A);
  - BGRA order: ch1→z, ch2→y, ch3→x, ch4→w.
- **+0x10 mask float4**:
  - 0 → (1,1,1,0); 1 → (0,0,0,1); 5 → (1,0,0,0);
  - 4 → component i = layer i enabled (tool+0x3fd+i), for i < layer count;
  - 3 → Σ onehot over `selected` (fd40);
  - 2 → Σ onehot over `enabled` (`FUN_18034fc60`, block+0x54+l), except Shift with info[6]: (0,0,0,1).
- **+0x20 floor float4** (lower clamp):
  - modes < 2: (0,0,0,1), or (0,0,0,1/255) when the material has alpha paint (info[5], tool+0x465);
  - modes ≥ 2: 0.
  - So in Color mode alpha is forced to 1 unless the material paints alpha, and then it never reaches 0 [D values; intent I].
- +0x30 strength = block+4, +0x34 hardness = block+8.
- +0x40 = 1 iff every mask component in [0, layerCount) is non-zero.
- Mode 4 extras:
  - strength is negated while Ctrl is held;
  - +0x41 = Allow lowering;
  - +0x3c..0x3f = info[3] bits 0..3.

**CPaintStroke** (ctor 0x180350a30, begin 0x180357be0, end/commit 0x180358780, dtor 0x180357660) [D]:
- Six streams, indexed by effective mode 0..5. Per stream:
  - `orig[i]` at stroke+0x88+i·0x18;
  - `delta[i]` at +0x118+i·0x18 (float4 per element);
  - `dirty[i]` at +0x1a8+i.
- **Begin:** asks the target for its element list (vf 0x60). Then, per stream, reloads the target's cache (vf 0x70) when its change stamp (vf 0x68) moved, copies it into `orig`, and zeroes `delta`.
  - A missing stream is filled from the default table 12:0x181e00700 / 24:0x181e00720: streams 0–4 = (0,0,0,0), stream 5 = (1,0,0,0).
- **End:** for each dirty stream, `final = orig + delta`, then target vf 0x78 writes it, the cache updates, and the map refreshes.
- **Flood op** `FUN_1803581f0(stroke, params)` on stream `params.mode` [D]. With cur = orig+delta:
  - `new = cur + (value − cur)·strength·mask` (per component)
  - `new = max(new, floor)`
  - `delta = new − orig`
  - No upper clamp. No falloff or noise: every element of the target gets the same update.

**Paint targets for CMapMesh** (RebuildPaintTargets 0x18034ae00, CPaintTargetMesh ctor 0x1801950c0, vtable 24:0x181e009f0) [D]:
- **Candidate records:** the world walk 0x180860620 → 0x180193060 makes, for each CMapMesh, **one record per material slot** of the polymesh (count at polymesh+0x3448), via 0x180194960. The record holds kind 2, the slot's material (+0x10; the name in the mesh's own table 0x180cc67c0, not the whole-mesh override) and the slot index (+0x28). A slot without a name, or whose material has no paint kind, colour or alpha (the end of 0x180194960), gives no record [D 2026-12-25]: it is no target, the trace goes through it, and no brush or command writes it. Kind 1 = model, kind 3 = smart prop.
- **Record filter:** limit mode 1 keeps records whose object is selected (0x1808a0150) or passes 0x180866d90; other limit modes keep all records.
- **Element list** per limit mode:

  | limit mode | elements |
  |---|---|
  | 0, 1 | every corner of the mesh (0x180354eb0) |
  | 2 | the face selection (set 5) → corners of those faces (0x180cb5be0) |
  | 3 | the edge selection (set 4) → their vertices (GetVerticesOfEdges) → the vertices' corners (0x180cb5bf0) |
  | 4 | the vertex selection (set 3) → their corners (0x180cb5bf0) |

- The target then keeps only corners whose face uses the record's material slot (0x1808d93f0). The elements are **face-vertex (corner) handles** [D 2026-12-23: 0x180cb5bf0 calls 0x1808b19a0 for each vertex, which lists its incoming half-edges; a corner is its half-edge, whose record +0x44 is the row of the face-vertex streams at +0xb20].
- A target is created only if that list is non-empty. Models (CPaintTargetModel) and smart props (CPaintTargetSmartProp) only get targets in limit modes 0/1.
- **Material filter** `FUN_18034acd0` → `FUN_180193b30(targetMat, activeMat, kind = LimitToActiveMaterial ? 1 : 2, settingsMode)`:
  - no active material → pass;
  - kind 1 → same material;
  - kind 2 → same paint layout for the mode: 0 color flag, 1 alpha flag, 2–4 blend kind, 5 detail flag.
- **CPaintTargetMesh vtable** (24: vf10 0x1801958a0, vf12 0x1801954f0, vf13 0x180195480, vf14 0x1801955a0, vf15 0x1801956e0):
  - vf10 (+0x50) "has paint data" = the polymesh has a `VertexPaintBlendParams` stream;
  - vf12 (+0x60) world positions/normals of the corners, through the document's active deformer when there is one (0x180c1fde0: the normals first, then the points);
  - vf13 (+0x68) change stamp (sum of polymesh counters);
  - vf14 (+0x70) reads stream by name;
  - vf15 (+0x78) writes: adds the extra stream if missing (AddExtraAttributeStream), marks the mesh for undo, then mesh vf 0x760(1).

#### 1. Commands

All commands do nothing with zero targets (`tool+0x148 == 0`). Undo uses `UndoRecordStateWithDesc(history, …, text, 0)`, and each target write marks its mesh. None of these commands beeps [D].

- **FloodFill** 0x180351760 (Backspace; button Flood Fill) [D]
  - Requires the confirm `FUN_180351110` (below).
  - Undo **"Vertex Paint Fill"**.
  - For each target that passes the material filter: stroke, flood with the 0x180350cf0 params, commit.
  - **Uses the block's Strength.** It is a full replace only at strength 1.
  - Ctrl/Shift held at the time change the value or stream as in §0 (e.g. Shift in Blend fills the secondary stream).
- **Confirm** `FUN_180351110` [D]:
  - Only in limit mode 0 (Everything). It counts the *distinct objects* (target+0x78) whose targets pass the material filter and have **no** paint data (vf10 false).
  - If the count is > 1, a yes/no box asks "This operation will add paint data to %i additional objects, continue?" (0x18089c2c0). No aborts the command.
  - A count of 0 or 1 proceeds silently. Other limit modes never ask.
- **FloodDefault** ("Reset to Default") 0x1803518e0 [D]
  - No confirm. Undo **"Vertex Paint to Default"**.
  - Starts from 0x180350cf0, then overrides strength = 1 and value/mask/floor by **settings** mode (tool+0x258):

    | mode | value | mask | floor |
    |---|---|---|---|
    | 0 | (1,1,1,1) | (1,1,1,0) | (0,0,0,1) or 1/255 |
    | 1 | (1,1,1,1) | (0,0,0,1) | same as mode 0 |
    | 5 | (1,1,1,1) | (1,0,0,0) | 0 |
    | 2, 3, 4 | 0 | (1,1,1,1) | 0 |

  - Only targets that pass the filter **and already have paint data** (vf10). For a mesh that means it already has a `VertexPaintBlendParams` stream.
  - The stream is still the effective mode (+0x38 is not overridden).
- **Invert** 0x180351af0 [D]
  - Requires the same confirm. Undo **"Vertex Paint Invert"**.
  - On the effective-mode stream: `delta = ((1 − (delta+orig)) − orig)·mask`, so masked components become `1 − value`. No floor clamp.
  - Blend mode with info[6] (tool+0x466) set: mask.w forced to 0.
- **Remove** ("Remove Paint Data") 0x180351df0 [D]
  - Only if limit mode < 2. Undo **"Remove Paint Data"**. No confirm, **no filter by the active material** (a record exists only for a draw whose material can be painted, 0x180194960 / 0x1801967b0 / 0x180197b30: a mesh without one keeps its streams).
  - Runs only when there are targets (tool+0x148 count != 0) [D] (2026-12-11, 0x180351df0 line 21).
  - Iterates the *candidate records* (tool+0x130), not the targets: in mode 1 those passing the same filter as the targets
    (selected, 0x1808a0150, or selection state set, 0x180866d90; no selection manager → all); in mode 0 every paintable
    object in the map. Port: flood.ts removePaint → remove-paint-data.ts (tests targets.test.ts, remove-paint-data.test.ts).
  - Per record `FUN_180192e90` marks the object for undo, then by kind:
    - model: finds the vertex-paint component and removes its "VertexPaintBlendParams" override for (draw call, mesh) (0x1807ec4e0);
    - **mesh**: `RemoveExtraAttributeStream` 1, 2, 0, 4 (BlendParams, BlendParams1, TintColor, DetailWeight; PerVertexLighting is kept). Then `FUN_1808ea6c0(polymesh, 0)` (24: 0x1808ea6b0) **re-adds TintColor / BlendParams / BlendParams1 with default values when a material on the mesh still asks for them**. Then mesh vf 0x760(1);
    - smart prop: removes the element's "VertexPaintBlendParams" (0x1809d5660).
  - Targets are not rebuilt here.
- **BakeAmbientOcclusion** 0x180351f00 [D]
  - Undo **"Bake Ambient Occlusion"**.
  - Builds a raytrace environment (web/src/features/paint/ao-environment.ts) [D]: an environment of its own (0x1803574e0, flags 0), built by 0x1813982d0:
    - trace mode (block+0x24) 0: per target that passes the material filter FUN_18034acd0, in target order, the raytrace mesh (vf 0x58, mesh+0xf8) as an instance (0x181396d50) with the node's 3x4: a mesh with two such targets is in it twice; 1: the document world's environment (0x180885640 → 0x18092d790, world+0x2bd0) once at the identity, so every raytrace provider: meshes, model helpers, cables, prefab worlds and smart prop instances (SMART_PROPS_HAMMER.md §6.1 to §6.3). A node that does not show (+0x370) has no placement. CMapDoc::FrameUpdate 0x180883e60 flushes the pending providers (0x1809312e0) every frame, after the smart prop jobs;
    - an environment's flags are tested by the mask too: a mesh (0x1808f08c0) or model helper with `disableShadows` 1 has 0xa000 and lets every ray through; 2 (0x2000) and an entity's mesh (0x4000) do not;
    - raytrace triangles 0x180d3b2d0 (lib/mesh/raytrace-triangles.ts): faces with material index < 0 or face flags & 3 skipped; subdivided faces as their displaced corner grids, cells (A,B,C)+(A,C,D); other faces a polygon from corner 1 with the 2^level points a subdivided neighbour puts on each edge, Newell normal of all points, triangulated by 0x180d25020;
    - triangle flags = material flags 0x1808dbb20 (1 alphatest/translucent/bShaderBlended, 8 NeedsDynamicShadows, 0x10 mapbuilder.visblocker, 0x20 nodraw, 0x40 blocklight, 0x100 tools.toolsmaterial, 0x200 tools.reference_notrace, 0x800 detail, 0x1000 sky) | 0x20 for face flag bit 2;
    - precompute 0x181397a90 (float32 normal, plane d, dominant axis, two edge equations scaled to 1 at the opposite vertex; non-finite triangles removed); the solver's packet stream (mode +0x420 = 0, mask +0x424 = 0x8070, no callback: alpha-tested and translucent faces occlude) is SMART_PROPS_HAMMER.md §6.3 (`smart-props/rt-packet.ts`). The solver job on the port's environments gives the dll's floats bit for bit (`tools/re/smartprops/ao_emu.py`, ao-solver.test.ts: 48 corners kept, 800 run; a second check on map-like worlds, `ao_map_emu.py`: grid boxes, mirrored and nested placements, starts on corners, up to 32 samples a side, 258 corners, all equal). rcpps is the Zen 4's table: another CPU's Hammer can differ in a last bit. In trace mode 1 instances with equal box centres keep the order of the edits' history and heap addresses in Hammer, which no map file holds; here the document's order.
  - Auto Ground Plane (block+0x3c) adds two triangles (features/paint/ao-ground.ts): the active selection set's vf 0x158 box (0x18089f2b0: object sets their cached box, vertex / edge / face sets the selected vertices / edge end points / face vertices), in float32 x0 = min.x + (min.x − c.x)·10 (likewise x1, y0, y1), z = ((min.z − c.z) + min.z) − (off + off) with off = block+0x30; triangles (x0,y0)(x1,y0)(x1,y1) and (x0,y0)(x1,y1)(x0,y1). Their flags argument is the uninitialised stack slot holding x0, and the precompute keeps its low 16 bits as the flags, so the mask passes the plane by when bits(x0) & 0x8070 ≠ 0. An empty set (FLT_MAX box) gives infinite corners, which the precompute removes.
  - Shows a QProgressBar "Bake Ambient Occlusion..." with max = Σ element counts.
  - Per target, `FUN_1803583e0` takes each element's position and normal from CPaintTargetMesh vf12 (0x1808db0b0: the corner normal stream through the node's 3×3 matrix, VectorNormalize 0x18009f970) and runs the solver job 0x180d3a7c0 (features/paint/ao-solver.ts) with N = block+0x28, distance = block+0x2c, offset = block+0x30 [D]:
    - VectorVectors 0x180bfd030 on the normal; t1 = −right, t2 = up;
    - step = 1/N, half = step·0.5; per angle row (accumulator a) and radius column (accumulator b), both float sums of step: u = half + b, r = √u, θ = (half + a)·6.2831855, h = √max(0, 1 − u);
    - start = n·offset + p; end = (((cos θ·r)·t1 + (sin θ·r)·t2) + n·h)·distance + start;
    - ao = (rays with no hit) / N²;
    - `ao' = powf(ao, AOstrength·7 + 1)`, where AO strength = block+0x34 (default 0x3e124925, the float nearest 1/7 → exponent 2);
    - `new = cur + (ao' − cur)·strength·mask`, floor-clamped, into the effective-mode stream.
  - So AO goes into whatever mode or channels are active (Color → RGB).
- **CycleChannelsForward/Backward** 0x180350b50 (C / Mouse5 forward, Alt+C / Mouse4 back) [D]
  - Calls the active sub-panel (ui+0x78) vf 0x170(dir), then tool vf 0x178.
  - Multiblend vf46 0x18029f2c0: current = first regular channel (< layer count) whose preview is selected (default 0); then `SetPaintChannelEnableOther((cur±1) mod layerCount)`. Extra layers are skipped.
  - Height vf46 0x18029d660: only if the layer mask has > 1 bit; steps ±1 through layers in the mask (wrapping) and moves the selection (0x18029d1d0).
  - Color/Alpha/Detail: no-op.
- **CycleModeForward/Backward** 0x180350b90 [D]
  - Paint Mode combo (ui+0x88) index `(cur + (fwd ? 1 : count−1)) % count`; signals are not blocked, so UpdatePaintStream runs. Then tool vf 0x178.
  - **keybindings.json binds both M and Alt+M to CycleModeForward**; Backward has no key.
- **OpenColorPicker** 0x180350c20 (F) [D]: active sub-panel vf 0x178. Color panel (0x18029bfa0) opens its swatch's picker (0x181334230 on ui+0xf0); every other panel is a no-op.
- **DropTool** 0x1802ead40 (Esc) [D]: `SetActiveTool(g_SelectionModeToToolId[selection mode], 0, 0, 1)`, i.e. back to the tool for the current selection mode.
- **TraceAndLiftMaterial** 0x18034a2a0 (Shift+RMouse) [D]
  1. In the first view that answers vf 0x18, at the cursor, runs `GatherAssetsUnderCursor`. The first vmat found becomes the active material (`CHammerApp::SetActiveMaterial`), which triggers RefreshActiveMaterial through the event.
     No vmat in the list: the command ends here, nothing is selected. The list (ASSETBROWSER.md §2.6) has a mesh's hit face, the hit draw of a model or a smart prop part (else the entity's materialoverride) and an overlay helper's material; a static overlay counts as the mesh its source shape is, when that is hit-tested (vf0 0x1808fd4d0), its projected surface never.
  2. **Then**, if the first hit's node is in the world being edited (vf 0x500 = 0x180885690), it also selects what was hit:
     - **limit 1:** undo **"Select Mesh for Painting"**, then **adds** (op 2) the hit object, a node of any class, to the selection set for the current selection mode (its vf89 still refuses a node inside a closed instance). Modes other than 0/2 use set 1 (Objects).
     - **limit 2:** if the hit is a CMapMesh with a valid face, undo **"Select Face for Painting"**, then **adds** (op 2) that face to face set 5 (vf89 0x18091f530 does not ask whether the mesh can be selected).
     - In both cases it then refreshes the panel and RebuildPaintTargets.
     - Other limit modes only lift the material.
     - Port: `features/paint/trace-and-lift.ts`; before, it lifted from mesh faces only.
- **RebuildPaintTargets** 0x18034ae00: see §0; its last step is tool vf 0x8.
- **Activate** vf21 0x18034be20 [D]
  - RefreshActiveMaterial(0).
  - Highlight flags: tool+0x220/0x221/0x222/0x223 = HighlightPaintable && limit == 1/2/3/4.
  - tool vf 0x178.
  - If the document changed: rebuild targets, or clear them (0x18034c410) when there is no document.
  - Hooks: selection-changed (0x18034a290), the active selection mode's event, `EventProceduralObjectsUpdated_t`, and two more callbacks (0x180352ae0/0x180352b90/0x180350b50/0x180352d70; their roles are not followed).
- **RefreshActiveMaterial** 0x180353060 (bForce) [D]
  - Returns early if the material is unchanged and not forced.
  - Saves the outgoing material's state (mode, blend blocks 2/3, height block, tool+0x3fc..) into the map at tool+0x4a0, then restores the new material's state, or defaults:
    - mode -1;
    - blend blocks: value {0,255,0,0,0}, enabled {0,1,1,1,1}, selected {0,1,0,0,0};
    - height layers enabled {1,0,0,0}.
  - Kind 1: sanitizes both blend blocks (0x180352ed0):
    - channels that are not layers: enabled and selected cleared;
    - if nothing is selected, the first valid channel from 1 becomes selected and enabled.
    - Extra layers that are not selected get enabled cleared.
  - Keeps the current mode if the material still offers it; else Blend(2) or Height(4) > Color(0) > Alpha(1) > Detail(5); -1 if none.
  - Then RebuildPaintTargets, panel update, 0x1803529f0.

#### 2. Multiblend panel (CQToolPaintingUI_Multiblend, vtable 12:0x181e29a20)

- **Slots** (static metacall 0x1800874d0, moc order) [D]:
  0. OnMultichannelSettingsChanged 0x18029f140
  1. SetChannelEnabled(i, b) 0x18029e8a0
  2. SetChannelValue(i, v) 0x18029e910 (signals blocked)
  3. SetChannelSelected(i, b)
  4. SetPaintChannelDisableOther(i) 0x18029ec60
  5. SetPaintChannelEnableOther(i) 0x18029ee00
  6. ChannelCheckBoxClicked(i)
- **OnMultichannelSettingsChanged** [D]:
  - For every visible channel (i < layerCount, or an extra layer index) reads checkbox → enabled[i], slider → value[i] (int), preview "selected" (+0x2990) → selected[i]; hidden channels get 0.
  - Writes them to tool+0x33c (block 2) when the settings mode is 2, else to tool+0x39c (block 3).
  - Then 0x1803529f0 and the tool panel UpdateFromSettings.
- **ChannelCheckBoxClicked(i)** [D]: bold font while checked (fonts ui+0x180 / +0x170), then commits.
- **Slider 0..255:** commits through OnMultichannelSettingsChanged. Channel 0's slider is hidden and disabled (SetMaterial). The value only matters for channels whose checkbox is on (it feeds the value; the mask is `enabled`).
- **Preview click → SetPaintChannelEnableOther(i)** [D], for a regular channel i:
  - every visible j: slider = (j==i ? 255 : 0), selected = (j==i);
  - checkbox = (j ≥ i and j is a regular layer); extra layers are unchecked;
  - commit.
  - So channel i is painted at full and every higher layer is cleared, while lower layers are kept (the mask covers j ≥ i).
  - For i ≥ layerCount (an extra layer such as Wetness) it calls DisableOther instead.
- **Preview right-click → SetPaintChannelDisableOther(i)** [D]: every visible j: selected = (j==i), slider = (j==i ? 255 : 0), checkbox = (j==i); commit.
- **UpdateFromSettings** 0x18029f020 [D]:
  - block = settings+0xa8 if the mode is 2, else settings+0x108;
  - applies the brush rows (0x180297e20);
  - per visible channel: checkbox = enabled[i] (bold if on), slider = value[i], preview selected = selected[i].
- **SetMaterial** 0x18029e4c0 [D]:
  - Copies the info struct.
  - Row label: the extra-layer name if one exists, else the Channel label table (RGBA / BGRA set chosen by info[1]); an extra-layer row also gets a separator.
  - Slider shown only for visible channels other than 0.
  - Each preview renders the material with a fake blend vector: the one-hot of that channel (channel 0 = all zero).
- **What Shift and Ctrl do** [D]:
  - The checkbox set `enabled` is the paint mask.
  - The preview-selected set `selected` is what **Shift (PaintSecondaryBlend)** paints, at 1.0, into stream 3 = `VertexPaintBlendParams1`.
  - Ctrl paints 0 into the enabled channels.
- **AO group** (all modes): see BakeAmbientOcclusion.
  - block+0x24 trace mode, +0x28 sqrt samples (int), +0x3c ground plane [D].
  - +0x2c trace distance, +0x30 trace offset, +0x34 AO strength [D: the solver job reads them as distance and offset, the ground plane z uses +0x30].
- **Noise group** (Color, Alpha, Height): block +0xc type (None/Fractal), +0x10 seed, +0x14 octaves, +0x18 scale (stored 0.03), +0x1c intensity, +0x20 brush relative.
  - **No command reads them**: FloodFill, FloodDefault, Invert and BakeAO all use 0x1803581f0/0x1803583e0, which have no noise [D].
  - They can only affect brush strokes (the Paint drag 0x18034e7d0 / 0x1803506b0), which this pass did not follow.

#### 3. Data model (CMapMesh)

- **Storage** [D]: CHammerPolyMesh extra attribute streams, descriptor table 0x181769da0, 5 entries × 0x38 bytes: {name, +8 semantic index 0, +0x14 element kind 1, +0x18 type, +0x1c default float4}.

  | # | name | type | default |
  |---|---|---|---|
  | 0 | VertexPaintTintColor | 3 (float4) | (1,1,1,1) |
  | 1 | VertexPaintBlendParams | 3 | (0,0,0,0) |
  | 2 | VertexPaintBlendParams1 (no shipped material's vertex program takes it: ASSETBROWSER.md) | 3 | (0,0,0,0) |
  | 3 | PerVertexLighting | 3 | (1,1,1,0) (not paint) |
  | 4 | VertexPaintDetailWeight | 0 (float) | 1 |

  Element kind 1 is the face-vertex (corner) container (polymesh +0xb20/+0x1578) [D 2026-12-23: AddExtraAttributeStream 0x1808b49a0 switches on the row's +0x14: 0 = vertex +0xd0, 1 = corner +0xb20 with its subdivision samples +0x1570, 2 = edge +0x1fa8, 3 = face +0x29f8].
- **Which stream each mode writes** [D] (CPaintTargetMesh vf15 table {0,0,1,2,1,4}; read-name table 24:0x181e00780):

  | mode | stream | components |
  |---|---|---|
  | 0 Color | VertexPaintTintColor | xyz |
  | 1 Alpha | VertexPaintTintColor | w |
  | 2 Blend | VertexPaintBlendParams | channels 1..4 → xyzw (BGRA order swaps 1↔3) |
  | 3 Blend + Shift | VertexPaintBlendParams1 | same mapping |
  | 4 Height Offset | VertexPaintBlendParams | layer 1..4 → xyzw |
  | 5 Detail Density | VertexPaintDetailWeight | x |

  Blend and Height never coexist on one material.
- **Granularity:** per face-vertex (corner), per material slot [D handles / I name].
- **Unpainted mesh** [D]:
  - A stream exists only once painting adds it (vf15 AddExtraAttributeStream, filled with the table default) or a material asks for it (0x1808ea6c0).
  - If the stream is missing when a stroke starts, the stroke begins from the stroke default (0,0,0,0) (stream 5 = 1). For Color, the alpha floor then makes w = 1.
- **.vmap / DMX:**
  - Meshes: CDmePolygonMesh `faceVertexData` (CDmePolygonMeshDataArray) holds CDmePolygonMeshDataStream elements (name, standardAttributeName, semanticName, semanticIndex, vertexBufferLocation, dataStateFlags, data vector4_array/float_array). The upgrade visitor 24:0x18064d090 matches streams by `semanticName == "VertexPaintBlendParams"` [D string use].
  - `name` is `<semantic>:<channel>`, so `VertexPaintBlendParams:0` [D]: 0x1815dcab0 formats "%s:%i" from the layout row's name and channel. Port: `corner-layout-writer.ts`, `paint-writer.ts`.
  - Models: CDmExtraVertexData `m_ExtraStreams` → CDmExtraVertexStream {m_nDrawCallIndex, m_nMeshIndex, m_pVertexData → DmeVertexData with `VertexPaintBlendParams`/`VertexPaintTintColor`/`PerVertexLighting` vector4_array + `…Indices` int_array} (DOCUMENT.md).

#### 4. Not settled
- Brush strokes (Paint drag: falloff, hardness, noise use, Allow lowering, the height-layer bits at +0x3c) are outside this pass.
- Settled 2026-12-23:
  - material attr 0x8e4d84a0 is `VertexPaintUIAlphaBlendFactor` (below);
  - 0x1803529f0 is the highlight update ("Highlight Paintable Selection" below);
  - the vf14 read pads with **zeros**, not with the table defaults: 0x1801955a0 finds the stream by name with semantic
    index 0 (missing: count 0), 0x180195af0 → 0x180195d30 takes the element count from the type group (0x180ce3d40);
    under 4 it zeroes the whole result, then copies min(count, 4) elements. Port: `storedValue` in `paint-elements.ts`
    keeps DetailWeight as (x, 0, 0, 0).

## 3. Material

Tags: [D] settled by decompile / disassembly / data sweep; [I] inferred.
Hashes: MurmurHash2 over the lowercased name, seed 0x31415926 (same as `bindHash`). The inline
hashes in hammer (`FUN_1800a62e0(name, 0x31415926 ^ len)` + tail mix) lowercase too (disasm of
0x1800a62e0: `cmp al,0x19; add 0x20`) [D].

#### 1. Material attribute hashes

| hash | name | getter (IMaterial2 vtbl) | meaning |
|---|---|---|---|
| 0x643bc8aa | `VertexPaintUIPickColor` | +0x48 (bool) | offer **Color** mode |
| 0x405db7ef | `VertexPaintUIPickColorAlpha` | +0x48 | offer **Alpha** mode |
| 0x8e4d84a0 | `VertexPaintUIAlphaBlendFactor` | +0x48 | Shift in Blend paints blend-factor (A) instead of secondary blend (see 1.4) |
| 0x5ab80161 | `VertexPaintHeightBlend` | +0x48 | Height-offset material (kind 2) |
| 0x49c60cea | `VertexPaintLayerCount` | +0x50 (int, default 1) | kind-2 layer count |
| `VertexPaintHeightBlend_Layer%i` (i=1..N, runtime hash) | | +0x48 (default **true**) | kind-2 per-layer enable bit |
| 0xe8eb6131 / inline | `VertexPaintUI2Layer` .. `VertexPaintUI5Layer` | +0x50 (compared `== 1`) | multiblend with N layers |
| 0xad12291a (inline) | `VertexPaintUILayerOrderBGRA` | +0x48 | channel order B,G,R instead of R,G,B |
| 0x27952524 | `VertexPaintUIPuddles` (shader also spells it `VertexpaintUIPuddles`; same hash) | +0x48 | extra layer index 3 named "Wetness" |
| 0x41fb7d75, 0x7ba5b1e1, 0x0ab2ecec, 0x31d02c4a (table 0x182217f80, stride 8) | `DetailPropType_1`..`DetailPropType_4` | +0x60 (string) | any non-empty → offer **Detail Density** (FUN_1814af270) |

All confirmed by hash [D]. Names found in hammer.dll strings and in the shaders' `m_attributes`
(see 2.2).

#### 1.1 Paint-info struct (built by FUN_1801935c0 "DecodeMaterialPaintInfo"; RebuildPaintModes 0x18029a750, FUN_18034ae00 and FUN_180194960 inline the same code) [D]

| byte | meaning |
|---|---|
| +0 | blend kind: 0 none, 1 multiblend ("Blend"), 2 height offset, 0xff invalid |
| +1 | BGRA order flag |
| +2 | layer count (default 1) |
| +3 | kind 2: per-layer height-blend mask (bit i = layer i+1) |
| +4 | Color (`VertexPaintUIPickColor`) |
| +5 | Alpha (`VertexPaintUIPickColorAlpha`) |
| +6 | `VertexPaintUIAlphaBlendFactor` |
| +7 | Detail density (any `DetailPropType_N` non-empty) |
| +8 | CUtlVector<{int channel; CUtlString name}> extra layers |

The tool keeps a copy at tool+0x460 (FUN_180349d60 from FUN_18034ae00), so tool+0x461 = BGRA,
tool+0x466 = AlphaBlendFactor [D].

#### 1.2 Decision rule [D]
1. Material missing or resource type != `vmat` → no modes; error label (+0x90) hidden.
2. Read bytes 4..7 as above.
3. If `VertexPaintHeightBlend`: N = `VertexPaintLayerCount` (default 1). If N not in 1..4 → kind 0xff.
   Else kind 2, layers = N, mask bit i set unless `VertexPaintHeightBlend_Layer{i+1}` is present and false.
4. Else count which of `VertexPaintUI2Layer..UI5Layer` equal 1. More than one → kind 0xff.
   Else BGRA = `VertexPaintUILayerOrderBGRA`. First match UI{N}Layer → kind 1, layers = N. None → kind 0, layers 1.
5. Unless kind 0xff: if `VertexPaintUIPuddles` → append {3, "Wetness"}; kind 0 becomes 1.
6. Combo items, in this order, with item data: "Color"=0 if +4; "Alpha"=1 if +5; "Detail Density"=5 if +7;
   "Blend"=2 if kind 1; "Height Offset"=4 if kind 2. Each item also calls its sub-UI's SetMaterial
   (vtbl +0x168) with the paint info (UI objects at +0x48 Color, +0x50 Alpha, +0x70 Detail, +0x58 Multiblend, +0x68 Heightoffset).
7. "has modes" = !(kind==0xff || (kind==0 && !Color && !Alpha)). Widget +0xa8 visible = has modes,
   +0x98 visible = !has modes, +0x90 visible = kind==0xff. [D] (2026-12-10) The ctor 0x1802984a0 stores the
   QLabel "The active material does not support vertex painting." (style `font: 18px;`) at +0x98 (0x180299cd5,
   text 0x180299cec) and "ERROR: The painting material reported multiple blend states - this is probably a
   shader bug." (style `color: red; font: 18px;`) at +0x90 (0x180299c03, text 0x180299c1a); both start hidden
   (vf 0x58(0) at 0x180299c7d / 0x180299d4f), the Painting group +0xa8 starts shown, and the layout order is
   +0xa8, +0x90, +0x98, stretch. So a kind-0xff material shows **both** labels (0x18029a750 tail: +0xa8 =
   has, +0x98 = has ^ 1, +0x90 = kind == 0xff). No material resource (none, not a vmat): only +0x90 is
   hidden and +0xa8 / +0x98 keep their state; the mode combo is cleared first. Port changed: it showed
   only the error label for kind 0xff and hid the group with no material; now `paintPanelShow`
   (features/paint/paintinfo.ts) drives PaintToolPanel, tests in paintinfo.test.ts.
   Quirk [D]: a material with only Detail Density (kind 0, no Color/Alpha) still gets the "Detail Density" item but counts as "no modes".

#### 1.3 Multiblend channel UI (CQToolPaintingUI_Multiblend::SetMaterial 0x18029e4c0) [D]
- 5 channels 0..4. Channel i enabled if i < layers or i is in the extra list.
- Label: extra-layer name if any, else table 0x181e29bd0[i + BGRA*5]:
  RGBA order: "Channel 0", "Channel 1 (R)", "Channel 2 (G)", "Channel 3 (B)", "Channel 4 (A)";
  BGRA order: "Channel 0", "Channel 1 (B)", "Channel 2 (G)", "Channel 3 (R)", "Channel 4 (A)".
- The second checkbox (+0x110) is enabled only for enabled channels with i != 0.
- Swatch colour (RGBA float4): ch0 (0,0,0,0); RGBA order ch1 R, ch2 G, ch3 B, ch4 A; BGRA order ch1 B, ch2 G, ch3 R, ch4 A.
- So the channel index is the BlendParams component +1, and channel 0 is "base layer" (all zero).
- Wetness is channel 3, the B component of VertexPaintBlendParams (R in BGRA order).

Height-offset UI (0x18029cff0) [D]: 4 layers, layer i enabled if i < layers && mask bit i. Swatch = unit vector on component i (R,G,B,A).

RefreshActiveMaterial 0x180353060 [D]: it saves per-material tool settings in a hash map keyed by the
material name (FNV-1a + mix; entries 0x120 bytes, copy of tool+0x258..0x404). It re-decodes the
paint info, keeps the current mode if still offered, else falls back. For kind 1 it fixes both channel
sets (primary tool+0x2fc, secondary tool+0x35c, FUN_180352ed0): unsupported channels get disabled,
and if none is active the first valid channel >= 1 is made active. The fallback order is
5 → 1 → 0 → 2/4, later wins [D] (2026-12-10, 0x180353060 decompile lines 316–405): fb = -1; Detail
present → fb 5; Alpha → fb 1; Color → fb 0 (the "leftover variable" is lVar22, which is 0 since line 316);
kind 1 → fb 2 (after sanitising both channel blocks with 0x180352ed0); kind 2 → fb 4. Keep = the current
mode (tool+600) is one of those offered (5/1/0/2/4 by the same tests). Kind 0xff skips all tests → -1; no
vmat resource → -1. The current mode is the saved entry's or -1 when the material has none. Port already
matched (`pickMode`, features/paint/paintinfo.ts: offered → kept, else 2, 4, 0, 1, 5); tests added in
paintinfo.test.ts.

#### 1.4 Paint modes → vertex stream (table 0x181e00780, stride 0x50, indexed by mode) [D]

| mode | UI | stream |
|---|---|---|
| 0 | Color | `VertexPaintTintColor` (RGB) |
| 1 | Alpha | `VertexPaintTintColor` (A) |
| 2 | Blend | `VertexPaintBlendParams` |
| 3 | (Blend + Shift, secondary) | `VertexPaintBlendParams1` |
| 4 | Height Offset | `VertexPaintBlendParams` |
| 5 | Detail Density | `VertexPaintDetailWeight` |

Effective mode [D] (0x18034f6e7, 0x180350d30, 0x1801942de): if mode==2 and modifier 1
(`PaintSecondaryBlend`, Shift) is held, the mode becomes 3 unless the material has AlphaBlendFactor.
With AlphaBlendFactor and Shift (and no Erase), FUN_18034fe20 paints colour (0,0,0,1), which writes the
blend-factor A component of BlendParams. Erase is modifier 2 (Ctrl).
Stream defaults (descriptor table 0x181769da0, 0x38 stride, default float4 at +0x1c) [D 2026-12-23: 0x1808b49a0 reads +0 name, +8 semantic index, +0xc / +0x10 flags, +0x14 element kind, +0x18 type, +0x1c default]:
TintColor (1,1,1,1), BlendParams (0,0,0,0), BlendParams1 (0,0,0,0), DetailWeight starts with 1.
Shader vertex inputs (csgo_environment_blend vs): `VertexPaintTintColor` → COLOR0,
`VertexPaintBlendParams` → TEXCOORD4 [D].

#### 2. Where the attributes live in compiled assets

#### 2.1 Not in the vmat_c DATA block [D]
The DATA block (`m_intAttributes/m_floatAttributes/m_stringAttributes`) holds only
RepresentativeTexture*, WorldMapping*, PhysicsSurfaceProperties*, `layer_name_N`, `DetailPropType_N`
(string attrs, so Detail Density *is* in DATA) and a few others. No VertexPaint* names appear in any
of the 23,982 vmat_c (csgo + core).

#### 2.2 They come from the shader, resolved per material in RED2 `m_SearchableUserData` [D]
- Shader programs (`shaders_pc_dir.vpk`, `<shader>_pc_50_vs.vcs`) have `m_attributes` entries
  (`m_Name`, `m_type` 9=bool, `m_value` or `m_expr`). Some are conditional on static combos, for example
  csgo_environment_blend has UI2Layer=true/UI3Layer=false, and UI2Layer=false/UI3Layer=true when F_ENABLE_LAYER_3 is set.
- Every vmat_c's **RED2 block → `m_SearchableUserData`** lists those attributes already resolved for
  that material's features, e.g. `VertexPaintUI2Layer = 1`, `VertexPaintUI3Layer = 0`,
  `VertexPaintUIAlphaBlendFactor = 1`, `VertexPaintUIPickColor = 1`, `VertexpaintUIPuddles = 1`,
  `MaterialLayerCount = 2`, plus F_* features and the string attributes.
  What IMaterial2's getters return at runtime [D 2026-12-23, materialsystem2 20261124]: CMaterial2 (vtable 0x180129ae0)
  vf +0x48 0x18000ba80 (bool) and +0x50 0x18000bb80 (int) read one hashed int store at material +0x180, +0x60
  0x18000bd80 the strings at +0x3c0. 0x18000cb40 fills it from the vmat_c's m_intAttributes, then 0x18000e690 (per
  shader stage from 0x18000fa90, and from 0x180038000) with the attributes of the chosen shader combo. **RED2 is the same
  list as it stood when the .vmat was compiled [D 2026-12-24, resourcecompiler.dll].** CResourceCompilerMaterial::
  CompileResourceInternal calls 0x18010cad0, which walks the attributes of the chosen feature combo (+0x120 count, +0x128,
  0x58 bytes each): an expression is evaluated (0x181f8b7a0), a constant taken, a parameter (+0x30) looked up; Bool
  becomes 0 / 1, Int is cut to an int, Float and strings stay, a texture attribute becomes its .vtex name, vectors and
  matrices are left out. The runtime evaluates the attributes of the shaders the game has now, so an old compile can
  differ. Compared over all 23,994 vmat_c of csgo + core against the shipped programs: the VertexPaint names are equal in
  all but 2 (generic.vfx: primary_white_vertexcolor and one more have VertexPaintUIPickColor 1 in RED2, the shader none);
  MaterialLayerCount differs in 35 (hrts2_blend_*: RED2 1, the shader 2 or 3). Other names differ in more (BindlessResources is in no
  RED2; HasTexCoordTransform in 33 blend materials). Why RED2 differs there does not matter to Hammer: no runtime
  getter reads RED2, the store alone answers. The VertexPaintUI names are declared by the
  vertex programs only (all programs of the 237 shipped shaders read, 2026-12-24: no other stage has a VertexPaint name). Port: `features/paint/paint-attributes.ts` answers from the shader's table with the
  material's features (`/matinfo` `features`). 0x18000e690 writes over m_intAttributes, so the shader's value wins over the material's own. A shader the
  game cannot load is replaced by error.vfx (0x18000fe60), which declares none of these: such a material offers only Detail
  Density (its own strings). RED2 is read only from a server without `features` (browser-only). A shader an addon compiled itself is not
  in the table: `/matinfo` marks it (`addonShader`, the rule of materialsystem2 0x1800bdb60, I_CLOSED_G26_REST.md).

**Extraction recipe (per material):**
1. Read `<path>.vmat_c` from the VPK (ValvePak `Package.FindEntry/ReadEntry`, as in tools/thumbsrv).
2. Parse it with VRF (`new Resource().Read(stream)`):
   - `((Material)res.DataBlock).StringAttributes["DetailPropType_1..4"]` → Detail Density.
   - TextureParams / IntParams / FloatParams / VectorParams → layer textures and blend parameters.
   - The RED2 block (`res.EditInfo`, type ResourceEditInfo2) → `SearchableUserData` KV.
     Read these keys case-insensitively, all ints 0/1 unless noted:
     `VertexPaintUIPickColor`, `VertexPaintUIPickColorAlpha`, `VertexPaintUIAlphaBlendFactor`,
     `VertexPaintUI2Layer..UI5Layer`, `VertexPaintUILayerOrderBGRA`, `VertexPaintUIPuddles`,
     `VertexPaintHeightBlend`, `VertexPaintLayerCount` (int), `VertexPaintHeightBlend_Layer1..4`,
     `MaterialLayerCount` (int), and `F_*`.
     Fallback if RED2 is missing: the scratch dumper used `block.ToString()` on the RED2 block and
     parsed `m_SearchableUserData`. Treat a missing key as Hammer does: 0/false, LayerCount 1, HeightBlend_Layer true.
3. Apply the rule in 1.2.
- thumbsrv today reads only `Material.TextureParams`. web/scripts/sync-game.mjs reads only the VPK directory tree, not contents.

#### 2.3 What CS2 content actually uses (sweep of all vmat_c) [D]

| shader | resolved attributes | modes Hammer offers |
|---|---|---|
| csgo_environment_blend (1040) | PickColor, AlphaBlendFactor, UI2Layer (no F_ENABLE_LAYER_3) or UI3Layer (with it), Puddles if F_WETNESS | Color, Blend (2 or 3 layers, +Wetness on ch3) |
| csgo_environment (1761) | PickColor, AlphaBlendFactor, Puddles (148 have 1) | Color; Blend (ch0 + ch3 Wetness) if puddles |
| csgo_lightmappedgeneric (1380) | PickColor, UI2Layer | Color, Blend 2 |
| csgo_simple_2way_blend (44) | UI2Layer, AlphaBlendFactor, PickColor only with F_PAINT_VERTEX_COLORS | Blend 2 (+Color) |
| csgo_water_fancy (10) | UI4Layer, PickColor | Color, Blend 4 |
| csgo_complex / effects / static_overlay / glass | PickColor and/or PickColorAlpha | Color / Alpha |
| csgo_character, csgo_simple, generic | PickColor | Color |

No CS2 material sets `VertexPaintHeightBlend`, `VertexPaintLayerCount`, `UI5Layer` or
`LayerOrderBGRA`, so Height Offset and BGRA order never occur with stock content.
`DetailPropType_1..3` appear on 43 materials, `_4` on none. csgo_lightmapped_4wayblend's vs declares UI4Layer, but no vmat uses it.

#### 2.4 Sample multiblend materials (for rendering)
- `materials/cbble/cobblestone_wet_blend_2.vmat` (csgo_environment_blend, 2 layers + Wetness).
  - Textures: g_tColor1/2, g_tHeight1/2, g_tNormal1/2 (cobblestone_grass_blend_1_*).
  - Params: g_flHeightMapScale2=-0.361, g_fPuddleHeight=0.5, g_fPuddleBlendSoftness=0.08, g_fWetnessStrength=1, g_vPuddleSedimentColor.
  - Features: F_WETNESS, F_USE_NEW_BLENDING.
- `materials/cbble/brick_wall_11/brick_wall_11_plaster_blend_4.vmat` (csgo_environment_blend, F_ENABLE_LAYER_3, UI3Layer).
  - Textures: g_tColor1/2/3, g_tHeight1/2/3, g_tNormal1/2/3.
  - Params: g_flBlendSoftness2=0.025, g_flBlendSoftness3=0, g_flHeightMapScale1/2 = 2/1.5, g_flHeightMapZeroPoint1/2/3 = .575/.494/.794, g_vTexCoordScale3=(2,1).
- `materials/ar_baggage/concrete_slabs_wet_1.vmat` (csgo_simple_2way_blend, F_PAINT_VERTEX_COLORS).
  - Textures: g_tColorA/B, g_tNormalA/B, g_tMask.
  - Attributes: UI2Layer, AlphaBlendFactor, PickColor.
- Layer textures follow `g_tColor{N}`/`g_tNormal{N}`/`g_tHeight{N}` (environment_blend) or `g_tColorA/B` (2way).
  `layer_name_N` string attrs name the source layer vmats.
- Full per-material dump: scratchpad `vmats.tsv` (columns: mod, path, shader, then `ia:/fa:/sa:/va:/ip:/fp:/tp:/vp:/su:` key=value).

#### 3. Visualization options

Settings struct = tool+0x254. The UI loader FUN_180299da0 takes `settings`, and the moc metacall
CQPaintToolUI 0x180086270 writes tool fields directly; each write then calls FUN_1803529f0
(settings changed) and FUN_180299da0 [D].

| UI | slot (metacall case) | field | settings offset |
|---|---|---|---|
| Highlight Paintable Selection | SetHighlightPaintable (0) | tool+0x44b | +0x1f7 |
| (Paint on BB) | SetPaintOnBB (1) | tool+0x44a | +0x1f6 |
| (Limit to material) | SetLimitToMaterial (2) | tool+0x44c | +0x1f8 |
| Debug Mode | SetDebugMode (3) | tool+0x44d | +0x1f9 |
| Show Verts | SetShowVertsEnabled (4) | tool+0x449 | +0x1f5 |
| Debug Channel | SetDebugChannel (10) | tool+0x450 (int 0..3) | +0x1fc |
| Paint mode combo | (11) | tool+0x258 | +4 |

- **Show Verts** [D], CToolPainting render 0x18034d287 (`this` = tool+0x10, so offsets are −0x10):
  - Drawn when the paint target is active, ShowVerts is on and Debug is off, or while SampleVertexColor (V, modifier 4) is held.
  - Each gathered vertex gets a 3-px point (FUN_181415920 size 3.0).
  - The point's colour is the stored stream value for the current mode, the raw float4 → RGBA8, (int)(v·255) & 0xff.
  - In effective mode 3 the colour is instead the grey dot product of the value with the active secondary channel mask (BGRA swaps R/B).
- **Debug Mode** [D], CPaintTargetBase::vf2 0x180194280 (vtbl 0x181e00948 slot 2, used by 4 paint-target classes):
  - For each vertex it uses the effective mode's stream (vtbl +0x68/+0x70 fetch it, cached per mode) and takes component `DebugChannel` (0..3 = R,G,B,A).
  - It draws a line from the vertex along the normal, length 6 + 0.3·(i mod 10), and a 3-px point at the vertex. Both are greyscale ((int)(v·255) & 0xff, alpha 255). Port: `vert-colors.ts` debugVerts.
  - Vertices beyond the stream's length are drawn **red**, meaning no paint data.
  - It is a tools overlay (lines and points), not a shader render mode. The mesh keeps rendering with its own material.
  - The channel combo is enabled only while Debug Mode is checked.
- **Highlight Paintable Selection** [D] (FUN_1803529f0, CToolPainting::vf21 0x18034be20): with it on, CBaseTool highlight flag tool+0x220+(k−1) is set for the current "Paint On" limit mode k = settings[0] (tool+0x254, 1..4). The only reader is the paint tool's own view drawing 0x18034c4c0 (vf2 of tool+0x10, pass 5) [D 2026-12-23; they are no base-tool flags]: +0x221 draws the faces selection set (type 5, 0x18091f690 with flags 0x22), +0x222 the edges set (type 4, 0x1809188e0), +0x223 the vertices set (type 3, 0x180910860), and +0x220 (Selected Objects) the world box of every paint target in white (0x180865690, 0x181412b60), 2D views too, in the view's base render mode (3 or 0x1b, 0x18016e4d0: 1 px, depth-tested). With no paint mode (tool+0x258 = −1) it draws nothing at all. Port: Scene.tsx (sets), `paint/target-boxes.ts` + `TargetBoxes.tsx` (boxes, missing before).
- No shader combo or render mode named for vertex paint is involved. Painted meshes render through their own material, which reads `VertexPaintTintColor` (COLOR0) and `VertexPaintBlendParams` (TEXCOORD4) [D from vs signature].
  Port: `tools-vis/mesh-streams.ts` gives both to the CS2 programs (added 2026-12-25; before, the programs read zeros and a blend material showed its first layer).
  - The paint settings have no link to the ToolsVis mode [D, 2026-12-23]. hammer.dll writes the attribute ToolsVisMode
    (0xc6767b23) only in the view's attribute writer 0x1801773f0 (0x1801774e7: 1 in the fullbright block; 0x18017757a: 0x3c
    in draw mode 8) and through the Tools Visualization Mode list (0x18144abf0, handed over by 0x1801ec110); the pane
    settings save and load its choice (0x1801ee520, 0x1801ee5a0). 0x1803529f0 writes only tool+0x220..+0x223 and asks for a
    redraw (0x181420500). g_nToolsVisMode (0x50e7f81d) is not in hammer.dll.

#### Unsettled
- RefreshActiveMaterial's fallback-mode tie-break, and the decompiled tail after line 400.
- The stream-descriptor field layout (0x181769da0) beyond name and default.
