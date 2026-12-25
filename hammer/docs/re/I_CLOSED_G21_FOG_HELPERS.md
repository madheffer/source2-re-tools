# G21 [I] items: FOG_HELPERS group

hammer.dll 20261112 (Ghidra / ReVa :8081 and `tools/re/binaries/hammer_20261112.dll`), tier0 20261112, scenesystem
20261124 (the build SKYBOX.md uses). [D] = read in the decompile or disassembly.

| # | item (file:line as it was) | result |
| --- | --- | --- |
| 1 | fog/fog-curve.ts:56 FUN_180216690's float read of a non-number | CLOSED |
| 2 | fog/fog-entities.ts:6 the world's entity order is the document's | CLOSED (reversed; Hammer's order is run-dependent); round 2: shown / world filters ported |
| 3 | fog/fog-entities.ts:14 the list's order is the entities' (attach order on load) | NOT CLOSED |
| 4 | helpers/sky-order.ts:11 a new record goes at the end | CLOSED |
| 5a | helpers/helper-shapes-extra.ts:39 keyvalue colour alpha 255 (frustum) | CLOSED |
| 5b | helpers/helper-shapes-extra.ts:136 a non-positive range draws nothing (lightcone) | CLOSED (the [I] was wrong); round 2: tanf / powf bit-exact |
| 6 | tonemap/tonemap-controls.ts:15 the slider clamps to 0 (+ test:9) | CLOSED |
| 7a | tonemap/tonemap-params.ts:11 field ↔ key by name and order | CLOSED |
| 7b | tonemap/tonemap-params.ts:12 a volume counts when the camera is inside or it is master | PARTLY: list rules closed, box test still [I] |

## 1. Cubemap fog curve: a value that is not a number

Was: `fog-curve.ts:56` "a key value that is not a number [I: FUN_180216690's float read of a non-number]".

Functions read:
- **FUN_180216690** (KV3 → float, 97 callers): switch on the basic type `(kv >> 2) & 0xf`: 1 null → 0; 2 bool → its
  byte; 3 int64 → `cvtsi2ss`, then `cvttss2si` back and, if not equal, `V_StringParseError(2, ctx, "Cast of %s loses
  value information (returning %s)")` (the rounded float is still stored, 0x180216803); 4 uint64 → if subtype
  (`kv >> 10` byte) is 0x1b "Pointers cannot be used as numeric values" and 0, else the unsigned conversion
  (`(v >> 1 | v & 1)` converted then doubled for v ≥ 2^63, i.e. correctly rounded) and the same check through the
  2^63 split; 5 double → `cvtsd2ss`; 6 string → `V_StringToFloat32(s, 0, 0, 0, 2, ctx)`; default →
  "Unsupported KV3 basic type '%s' (%d)!" and 0.
- **V_StringParseError** (tier0 0x1801653c0): with a listener and `flags & 0x10` clear calls 0x1800d3550, which
  builds a message with **severity 2** at +0x10 and calls the listener's vf0.
- **CKV3TransferContextBase::vf0** 0x1813f9b60: `if (msg->severity == 2) ctx->ok(+8) = 0`. The context ctor
  0x1813f9470 sets +8 = 1; FUN_1800ba410 returns +8; FUN_1800f9210 treats 0 as "LoadKV3ObjectInPlace error" →
  "Failed to parse cubemap fog curve" + default keys (already ported).
- **FUN_18009d7a0** ("Class data is a '%s', not a table"): the same message with severity 2 (local_38 = 2).
- **V_StringToFloat32** tier0 0x180018ff0 with flags 2: null or "" → 0, no error (the error there needs flag 0x20);
  else whitespace 9..13 / ' ' skipped, one '+' skipped with 0x180018010 (severity **1**, not an error), fast_float
  general parse; nothing parsed, a fast_float error, or text left over (no end pointer) → V_StringParseError → error,
  return the default 0. Whitespace only therefore errs while "" does not.
- **FUN_180c11ac0 / FUN_180c108f0 / FUN_180c10a90**: `m_spline` / `m_tangents` resized to the value's array count
  (0, no error, for a non-array), each element deserialized; **FUN_180c11e00** (spline key): a null element reads every
  member from the null value (no error), a non-table errs; x, y, m_flSlopeIncoming, m_flSlopeOutgoing all through
  FUN_180216690 (so an error in any of the four counts). **FUN_180c12130** (tangent element) → **FUN_180c10c30**
  (enum read, flags 10 = error): string → name lookup over the six CURVE_TANGENT_* (unknown → 1, no error); bool → byte;
  int64 → error unless it is an int32 (`movsxd` of the low half equals the value); uint64 the same compare (so a
  value ≥ 2^64 − 2^31 passes); double → `cvttsd2si eax`, `cvtdq2pd`, `ucomisd` + `jp` (NaN, fractions, out of range
  err); others err. m_vDomainMins/Maxs go through FUN_1813efeb0, which has no context and reports nothing.

Port: `lib/kv3/kv3-typed-read.ts` (new): `TYPED_KV3` parse options (numbers keep tier0's int64 / uint64 / double
types via `kv3WordType`; an untyped word fails the load), `bigIntToF32` (single rounding, as cvtsi2ss),
`kv3ReadFloat32` (FUN_180216690 with the ok flag). `lib/mesh-import/tier0-parse.ts`: `stringToFloat32Checked`
(V_StringToFloat32's ok; `stringToFloat32` now wraps it). `features/fog/fog-curve.ts`: typed parse, all four key
members and the tangent members checked, null elements read 0 without error, tangent enum errors.
Tests: `fog-curve.test.ts` (number strings, '+', bool, null, "" vs whitespace, trailing text, 16777217 int vs double,
tables, y / slope errors, null and non-table elements, tangent int32 / uint64 / 1.5 / 2^31), `kv3-typed-read.test.ts`.
Perf: runs once per curve key text (cubemap fog entity edit); no per-frame cost.

## 2. Cubemap fog: which env_cubemap_fog is "first"

Was: `fog-entities.ts:6` "[I] the world's entity order is the document's".

- **FUN_1808842a0** calls **FUN_1808826d0**(doc, "env_cubemap_fog", out): `CGameData::FindClass`, then walks the
  table at doc +0x160 slot by slot (+0x168 data, +0x174 slots, 0x18-byte entries {hash word, node, GDclass}, empty
  slot = 0x80000000) and keeps nodes whose class matches, shown (+0x370), with a parent world, a document (vf 0x4f8)
  and that pass a per-world visibility test (world +0x370, FUN_180866bc0, FUN_180861500 / FUN_18098f5c0, memoized
  in a local hash per world).
- The table's writer: **CMapEntity::vf269** 0x1808967a0 → FUN_180894570 (remove) then **FUN_180894580** (insert):
  key = the node pointer, hash = murmur3 fmix64 (`(k >> 33 ^ k) * 0xff51afd7ed558ccd`, again with
  0xc4ceb9fe1a85ec53, folded to 32 bits), slot = hash & (size − 1), growth at 3/4 load (FUN_1800f7560), linear
  probing with displacement (FUN_1800f7800).
- So the order is that of the nodes' heap addresses' hashes: it differs between runs and nothing in the document
  fixes it. The port keeps document order, which is one order Hammer can produce.

Changed (round 1): comment in `fog-entities.ts`. No behaviour change, no test.

### 2b. Round 2: the shown and world filters (CLOSED, g21-fog-inputs)

Round 1 left "[O] the shown / world-visibility filters are not applied". FUN_1808826d0 (hammer.dll 20261112) keeps a
table node only when (decompile lines 79-81, 117-147, 298):

```
cls == FindClass(name) && node+0x370 != 0
  && (world = CMapNode_GetParentWorld(node)) != 0 && node->vf0x4f8(0) != 0
  && visible(world)                       // memoized per world in a local hash (fmix64 of the world pointer)
visible(world) = world+0x370 == 0 ? false
               : !FUN_180866bc0(world, 0) ? true            // = FUN_180864c00(world, 0) > 0
               : any r in FUN_180861500(world): FUN_18098f5c0(r)
```

**+0x370, its writers.** A store scan of hammer.dll 20261112 for byte/word writes to `[reg+0x370]` (every function in
.pdata) finds, for map nodes, only:
- `CMapNode_InitAttributes` 0x180867800: `mov word [rbx+0x370], 0x101` (visible, selectable);
- `CMapNode::vf193` SetVisibilityState 0x180854990: `if (v != +0x370) { +0x370 = v; renderables, parent bounds
  (0x1808670d0), vf 0x758 / 0x760 / 0x768, doc notifications }`.

(The other hits, 0x18056b7f0, 0x180f4b3b0, 0x180f9cdb0, are other classes: a CModelDocNode setter, a 0x378-byte
factory, an int-vector helper.) vf193's callers are `UpdateNodeVisibility` 0x180894ca0, which stores
`IsNodeVisible(doc, node, r8)` 0x180891cd0, and CMapCordon's override (TOOLBAR.md). 0x180894ca0 does not set r8 itself;
its callers pass 0 (0x180887e57, 0x18088c6e9, 0x18088c7b9, 0x18088dc5b `xor r8d, r8d`) or the walk context's +8, which
the full refresh 0x18088db30 sets to 0 (`local_28[1] = 0` before `FUN_180860620(doc+0x88, 0x180894b60, local_28)`).
So +0x370 = IsNodeVisible(doc, node, 0). 0x180891cd0 first recurses into `CMapNode_GetParent` (lines 13-14): a node
is visible only if its parent is; then the visgroup / world-layer tests, the quick-hide set (mode 0), the filter mask
and vf107 0x180851880, then the cordons or `node == doc+0x88`. The browser already ports the per-node parts as
`viewport/selectable-nodes.ts` `visibleTest` (hidden = force_hidden +0x366, quick hide and hidden sets with their
subtrees, cordons, view filters, hidden cordons), but not the recursion for `hidden` (a child of a force_hidden group)
nor the world's own flags. New `shownTest(st, byId)` there: the node and every ancestor pass `visibleTest`, and
`worldShown(st)` holds.

**The root world.** CMapWorld (vtable 0x181775920) keeps the base vf107 0x180851880 (slot 0x358): vf 0x408 / 0x150 /
0x440 → 0x18009db60 (`xor al, al`), vf 0x410 / 0x438 / 0x400 → 0x180089680 (`mov al, 1`). So for the world only
force_hidden (+0x366) and, with the editor-only filter (mask 0x10, the world never selected), editorOnly (+0x365)
count; it has no parent; it is in no quick-hide or selection set; GetParentWorld(world) is null (the layer test is
skipped); the cordon test ends `return node == doc+0x88`. Both attributes are registered for every CMapNode by
`RegisterEmbeddedProperties` 0x180861b30 ("Force Hidden" / "Visibility", serialization name `force_hidden`;
`editorOnly`) and CMapWorld saves them (DOCUMENT.md). The browser has no world node: `lib/vmap/world.ts`
`readWorldVisibility(file)` reads them from the session's file; `worldShown` applies the vf107 rule.

**World visibility test.** A shown node's world is shown (the recursion reaches the world through its parents), so
`world+0x370 == 0` never removes a node that passed the first test. `FUN_180866bc0` = `FUN_180864c00(world, 0) > 0`:
FUN_180864c00 counts the element's `target` attribute referrers whose vf 0x858 is 0 / 1 (cached at +0x388 / +0x38c;
CMapInstance and CMapPrefab vf 0x858 are both 0x180070e00 `xor eax, eax`). FUN_180861500 collects every `target`
referrer (FUN_180857eb0 mode 0); FUN_18098f5c0 = `+0x370 && +0x55c`, and +0x55c is written only by the CMapInstance
init paths 0x18098a340 / 0x18098f6e0 (`mov dword [rdi+0x55c], 0x10101`; scan of every store to +0x55c..+0x55e). In
the browser document the world is no node and the loader resolves `target` to node ids only, so no instance can
name the world: the referrer branch never applies and the world test reduces to the node's own shown test.

**Which document.** CMapEntity::vf269 0x1808967a0 inserts the node into its own document's table (GetMapDoc vf
0x4f8). The view asks the session's document (SetupRenderLayers 0x1801743a9: `rcx = view+0x58 → +0x20 → +0x138, +0x10`).
An open prefab's content belongs to the prefab map's document, so it is never listed: in the browser that is the
content under the prefab edit root (`props.prefabEditRoot`, prefab-content.ts).

**Port.** `features/fog/fog-entities.ts` `listedCubemaps(state, cubemaps)` (FUN_1808826d0's list; `pickCubemapFog`
then runs FUN_1808842a0's pick over it); `MapFog.tsx` reads it through a store selector.
`features/viewport/selectable-nodes.ts` `shownTest`, `worldShown`; `lib/vmap/world.ts` `readWorldVisibility`.
Tests (`fog-entities.test.ts`): hidden entity and entity under a hidden group not listed, and the pick skips a
selected hidden one; quick-hidden; editor-only with editor-only objects off (selected kept); world force_hidden /
editorOnly; open prefab content; identity kept.

**Perf.** `fogNodes` (the candidate list) still patches along the edit trail. `listedCubemaps` returns a constant
at once when the map has no env_cubemap_fog (no state read). With k candidates, a store write is compared on its
13 inputs' identities (O(1)); when one changed, it reads the visibility sets the views already compute for the same
state (cordonedOut, filteredOut, docHiddenIds: memoized and trail-patched, shared caches) and walks k parent chains
(O(k · depth) through `instanceIndex(nodes).byId`). No pass over the map of its own; no per-frame work.

Found on the way [O]: `visibleTest` (and the views' Scene filter) do not hide the children of a force_hidden group
nor honour the world's force_hidden / editorOnly, which IsNodeVisible's recursion does; only the fog list applies
it here (Scene.tsx is not mine to change).

## 3. 3D skybox map list order (attach order on load) — closed 2026-12-18 (LIGHTS.md §12)

Closed on branch claude/light-shadows-styles-ef7ead: CMapNode vf251 0x180856ee0 attaches each new helper (vf 0x48 with
the document) from CreateHelpers, which OnAddedToDocument runs; the load 0x18088c530 adds the nodes in a preorder
walk of the children (FUN_180864a30 / FUN_180864f00), the loader's node order. The history below is the G21 attempt.


Was: `fog-entities.ts:14` "[I] the list's order is the entities'". LIGHTS.md already had the list rules (entries
appended in creation order, never removed); what remains is the order CExternalMapHelper vf9 (0x1808018c0, vtable
0x181758870 slot 9) runs on a load. Tried: CMapEntity vf71 (0x180984540 → CMapNode::vf71 0x18084ffc0,
FUN_18088e8e0), FUN_180869070 (helper vf 0x40 / 0x50, not 0x48), the vtable callers of slot 0x48 in the document
range; the post-load pass FUN_180892d80 runs its work through IMultipleWorkerJob (0x180890b90), so the order may even
be a thread race like the sky bindings. Not traced in this pass; the [I] stays.

## 4. Sky order: a new cull record goes at the end

Was: `sky-order.ts:11` "[I: the insert site is not traced; the dense [0, count) loop implies it]".

Found by scanning scenesystem 20261124 for writes of a record pointer to object +0x20 next to `count` (+0xc) and the
`(i*3) << 4` record stride:
- **0x1801497e0** (add an object to a world) and the block at **0x1800d50ef** (move it to another world, object
  +0xb8 = the new world): array = world + ((~(flags >> 26) & 1) + 5) · 0x20, i.e. +0xa0 with flag 0x4000000, else
  +0xc0; lock; if count == capacity (+0x10) → **0x1800d4f70**(array, max(capacity, 0x80) · 2), which allocates,
  copies records 0..count in order and re-points each object's +0x20; then `i = count; count = i + 1; rec =
  records + i·0x30; object+0x20 = rec; rec+0x28 = object; rec+0x20 = object+0x80; rec bounds = 0`.
- So a new record is appended at index count. The port already did this; comment updated in `sky-order.ts`.

## 5a. Frustum helper colour

Was: `helper-shapes-extra.ts:39` "[I] a keyvalue colour's alpha 255 (V_StringToColor)".

- **CFrustumHelper::vf15** 0x1807d64e0: for the colour key, `Color c = 0; V_StringToColor(value, &c, NULL, NULL, 0,
  NULL); +0x108 = c`; the float keys by V_StringToFloat32(value, 0) (see the note below).
- vf 0x250 = 0x1800e4c40 returns +0x108 unchanged; FUN_1807d6100 uses its alpha × 0.5 + 0.5.
- **V_StringToColor** tier0 0x180167560: the error path 0x180167843 writes (0, 0, 0, 255) to the output whether or
  not an ok pointer was passed; three numbers → alpha 255, a fourth sets it; hex RRGGBB[AA]
  (`lib/tier0/string-to-color.ts`, unicorn-checked).
- Port: the frustum now uses `stringToColor` for a present key (an unparsable value is black, alpha 255, not the
  grey default) and the factory's 0x80808080 only when the key is absent. Test `light-cone-helper.test.ts`
  ("CFrustumHelper colour").
- Note found on the way [O]: vf15 reads `_fov` / near / far / aspect with V_StringToFloat32(value, 0) (a present but
  unparsable value is 0); `numKey` in the port falls back to the default instead. Not changed here.

## 5b. Light cone helper

Was: `helper-shapes-extra.ts:136` "Lines only here; a non-positive range draws nothing [I]".

- **HelperFactory_lightcone** 0x1807d8590: args [inner key "innerconeangle" → +0x128, outer key "outerconeangle" →
  +0x178, colour key "color" → +0xd8, arg 4 V_atofloat32 → +0x1c8 (pitch scale, default 1)]; defaults att0 +0xa0 = 1,
  att1 = 0, att2 = 0, range +0xac = −1, colour 0, inner +0xc0 = 0, outer +0xc4 = 45, angles +0xc8 = 0, falloff
  +0xd4 = 1.
- **vf15** 0x1807d8800: colour key → zero, `V_sscanf("%f %f %f")`, **VectorNormalize** 0x18009f970, +0xbc = 1;
  attenuation0/1/2, falloff, range, inner, outer by V_atofloat32.
- **vf13** 0x1807d87a0: +0xc8 = the angles CMapEntity::SetOriginAndAngles hands every helper.
- **vf2** 0x1807d8a50: no range test at all. All attenuations 0 → att2 = 1; draws when att1·100 + att0·10000 +
  att2 ≠ 0. Matrix AngleMatrix(pitch·scale, yaw, roll) + entity origin. outer < 90: fans every 24° (24 … ≤ 361):
  closed polyline (range, r sin a, r cos a), (range, r sin p, r cos p), (0, 0, 0), r = tanf(outer)·(range + 0).
  outer ≤ 90: rings every 6° up to outer, t from the inner/outer cosines (powf(t, falloff) unless falloff is 0 or 1),
  quads between this ring and the previous (from (range, 0)), colour × t. Every polyline is FUN_1814170f0(…, closed)
  in render mode 3 (opaque wire), bytes (int)(c·255), alpha 0xb4. A negative range draws the cone mirrored behind
  the origin. Disassembly checked for powf's second argument (+0xd4 in xmm1, 0x1807d8ec1) and the pitch scale
  (`mulss xmm0, [rdi + 0x1c8]`, 0x1807d8b72).
- Port: `features/helpers/light-cone-helper.ts` (new; replaces the stand-in that drew filled fans, no rings, the
  `_light` fallback, an unnormalised colour and nothing for range ≤ 0). sinf / cosf / tanf / powf are the tier0 CRT
  routines ported bit for bit (round 2 below). Test `light-cone-helper.test.ts`. No CS2 FGD class uses `lightcone`.
  Perf: drawn only for a selected entity, ≈ 200 segments.

### 5b round 2: tanf and powf exact (branch g21-crt-tanpow)

Was: round 1 left `tanf` / `powf` as `Math.fround(Math.tan(…))` / `Math.fround(Math.pow(…))` ("the CRT's own last-bit
rounding of those two is not reproduced"). Now both are the routines Hammer runs, bit for bit.

**Which tanf / powf.** vf2 calls through hammer.dll's IAT: `call [0x18169d0d8]` (0x1807d8c32, 0x1807d8c52) is
tier0.dll!V_tanf, `call [0x18169d7d8]` (0x1807d8f04) tier0.dll!V_powf (V_sinf 0x18169d128, V_cosf 0x18169d130; pefile
import table of hammer_20261112.dll). In tier0_20261112 the exports are one-instruction jumps: V_tanf 0x180008300
`jmp 0x1802e7fc0`, V_powf 0x1800081a0 `jmp 0x1802e5260` (the statically linked AMD libm, like sinf 0x1802e66a0). Both
start with `cmp dword [0x1803ab28c], 0; jne <FMA3 path>`: the same flag crt-sincosf.ts follows (set by 0x1802de320
on FMA + AVX + OSXSAVE with XCR0 & 6 == 6), so the FMA3 bodies are ported: tanf 0x1802e8330, powf 0x1802e59c6.
MXCSR: the code depends on the default round-to-nearest (vcvtpd2dq) and no FTZ / DAZ (subnormal float results);
among the game's DLLs only soundsystem.dll imports Plat_SetDenormalsAreZero 0x180141270 (`or 0x8040`, paired with
Plat_RestoreDenormalsAreZero), and Plat_SetupFPUControlWord 0x1800086a0 (inputsystem) is `ret 0`, so the editor
thread runs with the default MXCSR.

**tanf 0x1802e8330** (`web/src/lib/mesh-import/crt-tanf.ts`); constants at 0x18033da10..0x18033daf8:
- exponent all ones → 0x1802e93ac → 0x1802e92f8: ±inf → 0xffc00000 (after `_handle_error` 0x1802cf0e0), NaN →
  quieted (`bts ecx, 0x16`).
- x → double, r9 = |x| bits. r9 > 0x3fe921fb54442d18 (pi/4) → reduce; else r9 ≥ 2^-13 (0x3f20000000000000) → the
  polynomial on x; else r9 ≥ 2^-27 (0x3e40000000000000) → `vfmadd132sd` x·x·x · 1/3 + x; else x unchanged (the
  `vmulss / vaddss` at 0x1802e8374 only raise inexact into xmm1).
- Polynomial (0x1802e839f / 0x1802e85b2): r2 = r·r; num = fma(r2, −0.017203248047148168 [da68],
  0.3852960712639954 [da60]); den = fma(r2, fma(r2, 0.01844239256901656 [da80], −0.5139650547885454 [da78]),
  1.1558882143468838 [da70]); tan = fma(r2·r, num/den, r).
- Reduction: |x| < 3373259264 (0x41e921fb40000000) → the medium one (vcvttpd2dq of fma(|x|, 2/pi, 0.5), rhead =
  fma(−n, 0x3ff921fb54400000, |x|), r = rhead − n·0x3dd0b4611a626331; the tail correction rr is computed and
  unused), else 0x1802e844b, instruction for instruction sinf's Payne-Hanek (0x1802e6b70; diffed with addresses
  normalised: identical, same 2/pi table 0x1803403b0), times pi/2 [dac8]. Region & 1 (masks da30 = 3, da40 = 1) →
  tan = −1.0 [dad0] / tan. Then `xorpd` with the sign of x [da50], `vcvtsd2ss`.
- crt-sincosf.ts now exports `payneHanek` and `reduceMedium`, which crt-tanf.ts reuses.

**powf 0x1802e59c6** (`web/src/lib/mesh-import/crt-powf.ts`, tables `crt-powf-tables.ts`); constants at
0x18033c244..0x18033c330:
- Specials, in the binary's order (ax / ay = |bits|): ay ≥ 0x7f800000 → y NaN: 1 when x = +1 (0x1802e5f10, a quiet
  NaN), else NaN; y = ±inf: NaN x → NaN, |x| = 1 → 1, else 0 or inf by |x| < 1 and the sign of y. ay ≤ 1.0: y = ±0
  → 1 (any x, quiet NaN too, 0x1802e5ed0); y = +1 → x (NaN x → NaN). ax ≥ 0x7f800000: +inf → y < 0 ? +0 : +inf;
  −inf → the same magnitude with the sign when y is an odd integer; NaN → NaN. x bits (signed) < 0x3f880000: x = ±0
  (0x1802e5c50) → y < 0 ? inf : 0, signed when y is an odd integer, y < 0 through the error routine 0x1802e9804
  (code 2 returns its argument); x < 0: |y| ≥ 2^24 (exponent > 0x4b000000) even, else `vcvtss2si` with the
  exceptions masked (`or 0x1f80`) and compared back: not an integer → 0xffc00000 (code 6), odd → result sign
  0x80000000 [c2ac]. The error routine returns the value it is handed for codes 1, 2, 6, 7, 9 and sets bit 22
  (0x1802cf230) for 3–5 (only NaN cases). JS has a single NaN, taken as the quiet one; the signalling-NaN branches
  are unreachable from a number.
- log |x| (0x1802e5a17): mant = bits & 0x000fffffffffffff, i = (mant >> 44) + bit 43 (`shr 0x2c; adc 0`), F =
  (i | 0x3fe00) << 44, f = mant | 0x3fe0000000000000, m = exponent − 0x3ff (int32 → double); r = (F − f)·INV_F[i]
  (0x180305a30); p = fma(r, fma(r, 1/3 [c264], 0.5 [c300]), 1.0 [c29c]); log = (m·ln2 [c26c] + LOG_F[i]
  (0x18033c330)) − r·p. The masks drop the sign, so a negative x uses |x|.
- Near one (0x1802e5bb9, x bits < 0x3f880000 and |x − 1| < 1/16 [c294]): q = d/(d + 2.0); u = q + q; u2 = u·u;
  c0 = u2·0.012500000003771751 + 0.08333333333333179, c1 = u2·0.0004348877777076146 + 0.0022321399879194482
  (`vmulpd / vaddpd` on [c2c0] / [c2d0]); log = d + ((u⁷·c1 + u³·c0) − q·d), u⁷ = (u2·u2)·u³. This branch then
  **jumps into the SSE2 exp** at 0x1802e535e (no FMA there); the sign word lives in xmm5's upper lane meanwhile.
- exp (FMA3 0x1802e5ac9): t = y·log; t > 88.72283935546875 [c274] → inf | sign (code 9); !(t > −103.2789306640625)
  [c27c] → 0 | sign (code 7); n = `vcvtpd2dq`(t·64/ln2 [c2f0]) (nearest even); r = fma(−n, ln2/64 [c284], t);
  p = r·fma(r, fma(r, 1/6 [c28c], 0.5), 1.0); v = fma(p, T, T), T = EXP_J[n & 63] (0x18033e330); the bits of v plus
  (n >> 6) << 52 (`vpsrad 6; vpsllq 0x34; vpaddq`), `vcvtsd2ss`, `vorps` the sign. SSE2 exp (0x1802e537e): r = t −
  n·ln2/64; p = (r·r)·(1/6·r + 0.5) + r; v = p·T + T, the rest the same.
- Tables: INV_F 257 doubles at 0x180305a30, LOG_F 257 at 0x18033c330, EXP_J 64 at 0x18033e330, dumped with pefile
  from tools/re/binaries/tier0_20261112.dll into the generated hex literals of `crt-powf-tables.ts` (they decode to
  exactly 1/F, log1p(i/256) and 2^(j/64)).

**Light cone math order** (disassembly 0x1807d8a50..0x1807d91b1, re-read for round 2): every op is one
mulss / addss / subss / divss / minss, no FMA; the port matches it op for op (attenuation test, pitch·scale, tan·0,
tan·(range + 0), the rings' (cos − co)/(ci − co), cos·t·range, sin·t·range, c·255·t, (int) bytes). Two branch forms
were brought in line with the flags: `if (outer <= 90)` is `comiss outer, 90; ja` (now `!(outer > 90)`), `inner < A`
is `comiss inner, A; jb` (now `!(inner >= A)`), A = `minss outer, a` (`outer < a ? outer : a`). They differ only for
a NaN, which V_atofloat32 never returns ("nan" → 0), so nothing drawn changes.

**Render mode 3 = opaque.** vf2 calls PushRenderMode 0x18141e850 with 3 for every polyline (0x1807d8d4a,
0x1807d9022). The table 0x181a3e230 (read from the DLL: `{3, 0x01}`, `{4, 0x11}`, `{6, 0x03}` …) gives mode 3 only
the wire-material flag, no translucent bit 2. That is static combo S_TRANSLUCENT = 0 of tools_wireframe, whose pixel
states have BlendEnable 0 in all 16 dynamic combos and no alpha test (HELPERS_LIGHTS.md, CArcRangeHelper, the same
static combo with D_NO_ZTEST). So the colour's 0xb4 alpha has no effect and the port draws the lines opaque
(alpha 1). HELPERS_LIGHTS.md called the cone "translucent (alpha 0xb4)": corrected there.

**Verification.**
- Native: tier0_20261112's sections mapped into RWX memory (no DllMain, imports or relocations), flag 0x1803ab28c = 1,
  tanf / powf called through ctypes on this FMA3 CPU: tanf on 600026 floats (every exponent including subnormals,
  both signs, the branch edges), powf on 315130 pairs (x over every exponent, near one, subnormal, (0, 1] for the
  light cone; y over 2^-27..2^8, integers −40..40, around 1; negative bases with integer y) kept off the error
  routine: the port matches every result bit for bit. fround(Math.tan) differed on 61, fround(Math.pow) on 18.
- An independent Python port of the same disassembly (math.fma) gave the 271 tanf and 290 powf bit patterns pinned in
  `crt-tanf.test.ts` / `crt-powf.test.ts` (specials, subnormals, negative bases with integer and non-integer y,
  overflow / underflow limits, the light cone's t^falloff); the ones off the error routine were run natively too
  (271 / 218 + 23 direct special cases): 0 differences.
- Against a correctly rounded reference: every vector is within 1 ulp of fround(Math.tan / Math.pow) and of a 400-bit
  mpmath value rounded to float. Where they differ the binary is the one that is not correctly rounded: e.g.
  tanf(0xc22d1048) = 0x3f5ee721 while the exact tan lies 5·10^-5 ulp below the midpoint (correct 0x3f5ee720);
  powf(0x3f8c3f2a, 0x43c06734) = 0x58d3c918, exact 0.008 ulp below the midpoint. Its double intermediates
  (≈ 2^-55..2^-60 relative error) cannot settle results that close to a tie. The tests pin five such tanf and four
  such powf inputs to the binary's value, and the C-vs-JS special cases (powf(1, NaN) = 1, powf(−1, ±inf) = 1).
- Tests: `crt-tanf.test.ts`, `crt-powf.test.ts`, `light-cone-helper.test.ts` (fan radius through crtTanf, the first
  ring through crtPowf). Perf (Node, measured): crtPowf ≈ 0.45 µs and crtTanf ≈ 0.19 µs a call; the cone calls
  tanf twice and powf at most 16 times, only for a selected cone.
- Doubt left: none in tanf / powf or vf2's own math. Outside this item, the polyline vertices are transformed by the
  render context's matrix stack (AngleMatrix 0x180c001f0 → 0x180c01500, PushTransform 0x18141e950) and on the GPU;
  the port applies `angleMatrix` / `mul` from lib/vmap/transforms.ts in double, as every helper does.

## 6. Tonemap slider below the minimum

Was: `tonemap-controls.ts:15` "the slider then clamps to 0 [I]" (and the test comment).

- The ctor 0x181324230, SetAutoValues 0x181324f60 and the slots 0x181325710 / 0x1813252c0 all compute
  `t = (v − min)/(max − min)`, `t < 0 ? FUN_1815b1000(t) : sqrtss(t)`, `setValue((int)(x · 1024))`.
- **FUN_1815b1000** is the CRT sqrtf: a negative non-NaN goes to 0x1815bf638 with the default result 0xffc00000; a
  user `_matherr` is never installed (0x1815cb0e4 tests the encoded pointer that the CRT init 0x1815bccc4 sets to the
  encoded null through 0x1815cb104, its only writer), so NaN comes back.
- `cvttss2si` gives 0x80000000 for NaN or anything outside int32; the ctor set `setRange(0, 0x400)`, and Qt 5.15's
  QAbstractSlider::setValue bounds to [minimum, maximum] → 0. The same holds for +inf and for values whose
  sqrt·1024 passes 2^31 (≈ v ≥ 1.4e14), which the port used to put at 1024.
- Port: `sliderFromScale` in float with that path. Tests in `tonemap-controls.test.ts`.

## 7. Post-processing volume params

Was: `tonemap-params.ts:11-12` "[I: field ↔ key by name and order]" and "A volume counts when the camera is inside
its box or it is a master volume [I]".

- **HelperFactory_postprocessing** 0x18019fc10: CPostProcessingVolumeHelper, appended to the global list
  DAT_18677ac80 (count DAT_18677ac78); the dtor 0x18019fae0 removes it with a memmove (order kept).
- **vf63** 0x1801a02d0 (attach): FUN_1808378e0 (V_atofloat32, 0 when absent) for +0xb8 (fade key), +0xbc
  minlogexposure, +0xc0 maxlogexposure, +0xc4 minexposure, +0xc8 maxexposure, +0xcc exposurespeedup, +0xd0
  exposurespeeddown, +0xd4 exposuresmoothingrange, +0xd8 exposurecompensation; FUN_1808379c0 (int, 0 when absent)
  ≠ 0 for +0xdc enableexposure and +0xdd master. **vf15** 0x18019feb0 sets the same fields on a key change
  (case-sensitive strcmp, V_StringToFloat64 / V_StringToBool).
- **0x180177b60**: min = +0xc4 > 0 ? +0xc4 : powf(2, +0xbc); max likewise with +0xc8 / +0xc0; powf(2, +0xd8); +0xcc;
  +0xd0; +0xd4. So an absent speed / smoothing key is 0, not 1 / 1 / 100 as the port had, and an absent
  enableexposure is off.
- **FUN_18017ac30**: this document's helpers (FUN_18081ffb0) in list order; the **first** with +0x9c set and master
  goes in (only it, `break`); then each non-master with +0x9c set whose box holds the camera: for every copy from
  FUN_180861040(entity, list, 2) the camera is taken into that copy's frame (FUN_1808a4550) and tested against the
  entity's local box +0x14c (FUN_180864de0 → FUN_18086d6c0: min ≤ p ≤ max per axis). 0x180177b60 walks the list
  from the end and takes the first with +0xdc; later masters are never seen and a disabled first master hides them.
- Port: `tonemap-params.ts` reads the fields as vf63, builds the list as FUN_18017ac30 and picks as 0x180177b60.
  Still [I] (7b): the box test is the node's own box around its origin (no instance copies, no rotation, not the
  +0x14c local box); +0x9c is taken as "not hidden"; list order is node order; FUN_180884700 (the document's own
  params, checked first) is not read. Tests in `tonemap-auto.test.ts`.
  Perf: per 250 ms tick, over the memoized volume list only.
- Round 2: 0x180177b60's three `powf(2, x)` calls (0x180177cc3 / 0x180177cef / 0x180177d0a) all go through the
  tier0 V_powf import 0x18169d7d8, so `tonemap-params.ts` `pow2` is now `crtPowf(2, x)` (lib/mesh-import/crt-powf.ts,
  bit-exact with tier0, see §5b round 2), not `fround(2 ** x)`. The same import serves the widget: slider → scale
  0x181325640 (`powf(v · 0.0009765625, 2)`, call 0x18132568e, constants 0x1817c8908 / 0x181e51c70) and f-stops →
  scale 0x1813252c0 (`powf(2, toFloat(text))`, call 0x1813252f3); `tonemap-controls.ts` uses `crtPowf` for both.
  [O] f-stops from a scale (0x1813251d0) is logf(scale) / logf(2); the port's logf is `fround(Math.log)`, tier0's
  V_logf is not ported.

## Area docs

LIGHTS.md §12, SKYBOX.md §5, HELPERS_LIGHTS.md (CLightConeHelper), BUILD_TONEMAP_MISC.md §2.2 / §2.6 point here.

## Independent check, 2026-12-24

Branch recheck-g21. Every row was read again by a second person against hammer.dll 20261112; the addresses are the ones that
person read in this check. "Not read" names what the row cites and this check did not open.

| row | verdict | read |
| --- | --- | --- |
| 1 fog curve floats | holds | 0x180216690, 0x180c11ac0, 0x180c108f0, 0x180c10a90, 0x180c11e00, 0x180c12130, 0x180c10c30. Not read: tier0 0x180018ff0 |
| 2, 2b first fog entity, shown / world filters | holds | 0x1808842a0, 0x1808826d0 (to about line 286), 0x180891cd0, 0x180894ca0 |
| 3 3D skybox map list order | not checked in full; the load walk is as LIGHTS.md §12 says (each node of the preorder walk gets vf 0x238 in turn, CreateHelpers attaches its helpers in order). The code belongs to branch skybox-3d | 0x1808018c0, 0x180856ee0, 0x18088c530 (to the node loop). Not read: 0x180801a50, 0x180864a30, 0x180864f00 |
| 4 sky order | holds | scenesystem 20261124 0x1801497e0 (asm). Not read: 0x1800d50ef, 0x1800d4f70 |
| 5a frustum colour | holds | 0x1807d64e0; tier0's V_CheckStringToColor natively |
| 5b light cone | fixed (e5e491ee) | 0x1807d8a50, 0x1807d8590, 0x1807d8800 (decompile and asm), 0x18141e220; tanf / powf natively, 60,000 values each, no difference |
| 6 tonemap slider | the clamp holds; the slots around it fixed (3fdd3653) | 0x181324230, 0x1813251d0, 0x181325640, 0x181325710, 0x1813252c0, 0x181325380, 0x181324f60, 0x18134ba50, 0x180078550. Not read: 0x1815b1000 |
| 7a, 7b tonemap params | holds | 0x1801a02d0, 0x180177b60, 0x18017ac30, 0x180884700 |

- **§5b above is wrong about two fields.** vf15 writes `attenuation0` to +0xa8 (0x1807d88e2) and `attenuation2` to +0xa0
  (0x1807d8936); vf2 weighs +0xa0 by 10000. So the test is attenuation2·10000 + attenuation1·100 + attenuation0. No CS2 class uses
  `lightcone`. vf2 also returns in orthographic views (0x18141e220); `helper-shapes.ts` drew the cone there until 2026-12-24.
- **§6:** the slider's valueChanged, not only a drag, runs both slots (ctor 0x181324230). Typing FStops changes the scale and
  typing Scale rewrites FStops (BUILD_TONEMAP_MISC.md §2.2).
- **Frustum number keys** (`helper-shapes-extra.ts`), fixed 2026-12-24: a key that is present and does not parse is 0
  (V_StringToFloat32 with default 0, 0x1807d64e0); so are the capsule's and the oriented box's (V_atofloat32, 0x1807d5750,
  0x180192b00) and the rectangle's (V_sscanf "%f", 0x1802b7270). The corners are Hammer's floats (V_tanf).
- **Rounded sines** (fixed 2026-12-24). `Math.fround(Math.sin(x))` is not tier0's V_sinf: over the light meshes 13 of 948
  floats differed. `barn-desc.ts`, `omni-split.ts` and `volume-meshes.ts` now run Hammer's float steps with the CRT ports
  and equal the DLL bit for bit (12,000 values). The earlier vectors hid it: their harness answered V_sinf / V_cosf / V_acosf
  with Python's; `solid_angle_emu.py` and `cap_mesh_emu.py` in `tools/re/lights` made them again with tier0's own.
  [O] Still in doubles: `csm.ts` after the tangent, `light-entity.ts` (units and solid angle), the box corners of
  `volume-meshes.ts` (Hammer meets planes, FUN_180bf9580).
