# G21 [I] items, group MISC (2026-12-11)

hammer.dll 20261112 (Ghidra / ReVa :8081) unless noted; tier0 and engine2 read from the archived DLLs in
`tools/re/binaries` (capstone). Status: 1, 2, 5, 7 and the backup locator item closed; 4 closed for the item it named,
with one narrower [I] left; 3 and 6 not closed (reasons below).

## 1. New document defaults (lib/vmap/new-file.ts:7) — CLOSED

**Was:** "the values a new document gets (editorbuild, camera placement) are [I] until CMapDocSession::InitNew is read."

**Read:**
- `CHammerEditorSession::InitNew` 0x1801332a0: formats "%s.vmap", `new CMapDocSession` (0xf20, ctor), name set
  (0x1808801d0), `AttachDocument`, main window adds the session (0x1801d5b20), vf12(1). No element values set here.
- `CMapRootElement_InitAttributes` 0x180888220 (root vf10): `isprefab` false; `editorbuild` (+0x100) and
  `editorversion` (+0xf0) added with **no value**; `defaultcamera` a new `CStoredCamera` element when not unserializing
  (datamodel vf 0x148 false → vf 0x98 creates it); `3dcameras` a new `CStoredCameras`; world, visibility, map variables,
  root selection set likewise; `m_bIsCordoning` / `m_bCordonsVisible` false.
- `CStoredCamera::vf10` 0x18086eb20: `position` = (0, 0xc47a0000, 0x447a0000) = **(0, −1000, 1000)**, `lookat` =
  DAT_181dced00 = **(0, 0, 0)** (read from .rdata).
- `CStoredCameras::vf10` 0x18086ec60: `activecamera` = −1, `cameras` an empty element array.
- Who writes editorbuild / editorversion: string xrefs (`strxref.py`) put both names only in InitAttributes. The writer
  is the save: `CMapFileManager::WriteDmxFile` 0x180981ad0 calls the owner's `IMapFileReference` vf0 before
  `SaveToFile` (datamodel vf 0x188). CMapDoc's IMapFileReference vtable (RTTI `.?AVCMapDoc@@`, offset 0) is 0x181767188:
  - vf0 0x18088d120 (PreSave): `editorversion = 400` (`FUN_1805ce7f0(root+0xf8, 400)`), `editorbuild =
    FUN_180097700()`, then nodeInstanceData (0x180acb410), world vf 1000, 0x1808937b0 (prefix element / asset refs),
    visibility vf 1000, root selection set (0x180ad5240), map variables (0x180a92b10).
  - CMapPrefab's IMapFileReference (offset 0x568, vtable 0x18177f308) vf0 0x1809936b0 → 0x18088d260: the same two writes.
- `FUN_180097700`: build number from the __DATE__ string at 0x181ddbbf8 = **"Nov 11 2026"**; months table 0x181ddbc40
  (11 names, Dec never compared), days 0x181ddbca0; `n = (day − 1 + days before month) − (int)((year − 1901) · −365.25)`,
  +1 when `(year − 1900) & 3 == 0` and the month index > 1; result `n − 0x88b3` (35000), cached in DAT_18677b060.
  For this build: 314 + 45656 − 35000 = **10970** (20261124: "Nov 23 2026" → 10982).

**Hammer behaviour:** a new map's `defaultcamera` is (0, −1000, 1000) looking at the origin, `3dcameras` −1 / empty.
Every save (map or prefab) writes `editorversion` 400 and `editorbuild` 10970 before serializing, so a saved file never
keeps an older value.

**Changed:** `web/src/lib/vmap/editor-build.ts` (new: `buildNumber` = FUN_180097700, `EDITOR_BUILD`, `EDITOR_VERSION`,
`stampEditorVersion` = the pre-save's two writes); `lib/vmap/save.ts` `storeVmap` stamps the root first (all three
callers are saves: session save, prefab save, create prefab); `lib/vmap/new-file.ts` skeleton uses the constants and
documents the camera defaults (they already matched). `purgeRefs` moved to `lib/vmap/purge-refs.ts` to keep save.ts
under 300 lines.

**Tests:** `lib/vmap/editor-build.test.ts` (build number, leap / December cases, a save stamps the root, new-doc
camera). The byte-identical round-trip tests (vmap, selection-sets, static-overlay, transform-pin, nav-link) now compare
against the source with the same stamp: a Hammer save of an older-build file changes those two ints too.

**Perf:** two attribute compares per save.

## 2. g_flConfigMaxCoord / 2 (features/physics/physics-hover.ts:26) — CLOSED

**Was:** `g_flConfigMaxCoord / 2 [I: CS2's 16384]`.

**Read:** FUN_18035f630 reads `*g_flConfigMaxCoord_exref` (an import of tier0.dll) and scales the unit ray by
`· 0.5`. tier0 20261112:
- export `g_flConfigMaxCoord` = .data 0x18039c40c, initial 16384.0; `g_nConfigMaxCoord` 0x18039c400.
- writers (disp32 scan of .text): the start-up config (fragment 0x18018c86d…): reads gameinfo `Engine2/MapMaxCoord`
  (string 0x18032f9a8) through the KV, and with no key stores 0x1803378b0 = **16384.0** into 0x18039c408 (the gameinfo
  value) and 0x18039c40c; then `Engine2/MaxObjectPosition`, and FarZ = maxcoord · 4 (`g_flToolsDefaultFarZ` 65536).
- `Worldsize_SetSessionMaxCoord` 0x18018cda0 (0 < v ≤ 16777216 → stores) and `Worldsize_ClearSessionMaxCoord` (back to
  the gameinfo value). engine2 20261124 imports them; its only callers are in 0x180083b2b, the client's connect
  ("CL: adopting server world extent …"), not the editor.
- `game/csgo/gameinfo.gi` has no `MapMaxCoord` (grep).

**Hammer behaviour:** the half length is 8192 in CS2 Hammer.

**Changed:** comment only (the constant was already 8192). **Tests:** none (no behaviour change). **Perf:** none.

## 3. Collision-model hover cast (features/physics/physics-hover.ts:7) — CLOSED 2026-12-24

Closed: the hit order was read in vphysics2 (0x1801f42f0 sorts by fraction) and the cast is ported
(PHYSICS_TOOL.md §4.1, `physics-hover-world.ts`). The text below is the state before.

**Was:** `[I: against the hover node's object too, not the whole world]`; PHYSICS_TOOL.md §4.1 claimed "the result is
the same, because the first view hit already picked the node". That claim is wrong.

**Read:** `CToolPhysics::vf44` 0x18035e860, `FUN_18035f630`, `FUN_18035f2b0`, `FUN_180b3cc30`, `FUN_180b3cd40`,
`FUN_1808479f0` (settings +0x31).
- vf44 asks the view for its hit records (0xd0 bytes; the 0x10 it passes is the flags, no count), picks the hover node (first that passes tool vf 0x1e0 and is
  not a nodraw face); a CMapPhysicsPin hover node skips the cast.
- FUN_18035f630 (Show Collision Models): the delta is the unit ray · g_flConfigMaxCoord · 0.5 with no view hits, else
  the unit ray · |start − point of the **last** hit record| (`count·0xd0 − 0xb8` = record count−1, +0x18 the point;
  no +1). `FUN_18035f2b0(world = tool+0x400, …)` is world vf 0x520 (a multi-hit ray query, 0x38-byte results; hits with
  fraction ≤ 0 or flag +0x32 skipped; body at +0x10) over the **whole doc world**. Each hit's body is looked up in the
  node→objects map (FUN_180b3cc30 walks every entry; owner +0x40 is the node) and the first whose node passes tool vf
  0x1e0 becomes the hover node (tool+0x3d8 is overwritten), with the point, body and anchor.
- Without collision models the cast is the same world query, filtered to the hover node's objects (FUN_180b3cd40):
  the port's per-node cast matches that.

**Why not closed:** porting it needs (a) every node's physics object outside a simulation, queried per mouse move
without scanning the map (the port builds statics only near simulated bodies, PHYSICS_TOOL.md §6.5), and (b) the order
of world vf 0x520's hit list, which lives in vphysics2.dll (Rubikon), not in hammer.dll. Neither is in the port. The
code [I] now states exactly what differs (whole world, last hit, no +1). PHYSICS_TOOL.md §4.1 corrected.

## 4. Quick-hide items outside the edited map (features/quick-hide/quick-hide-sets.ts:6) — CLOSED (one narrower [I])

**Was:** "[I] the quick-hide items outside the edited map are kept by vf 0x278; the browser has one document, so all
are kept."

**Read:**
- `CMapDoc 0x18088e180` (from session 0x18013ecf0), disassembled too: undo record; W = world of
  `0x180931a90(doc+0x98)` (the open-instance stack, top first, each entry's vf 0x10 = its root), else doc+0x88; R =
  that root, else doc+0x80, but only when doc+0x118 is set (written 1 by `0x1808786a0`, called from Activate; 0 in the
  ctor 0x180876760). For i < mgr+0x90 (the quick-hide sets, `0x18089fc80`): clone vf 0x28, vf 0xf8(clone, set, 1),
  **vf 0x278(clone, W, 1)**, name "Quick Hidden %s" (vf 0x258), `0x180a23710(R+0x250, name)`, `0x180ad3990(set, clone,
  2)`, `0x180a25a20(R+0x250, set, 0)`, clone vf 0x20(1). Then `0x1808a37c0(mgr, W)`.
- vf 0x278 = `CSelectionSet<CMapNode*>::vf79` 0x1801df660: collects the items for which vf 0x2e0 is false (mode 1) and
  removes them (`0x1801e15e0` mode 3 = remove). CObjectSelectionSet vf 0x2e0 = vf92 0x1809345e0: `0x180865260(node) ==
  W` (0x180865260 walks parents +0x198 until vf 0x100 IsWorld). So items outside W are dropped.
- `0x1808a37c0(mgr, world)` (disassembly: `test rdx, rdx; jne`): with world ≠ null it **clears nothing**; only the
  event EventSelectionQuickHide_t is posted (0x18089d2b0). ShowQuickHide 0x18088e540 is the caller passing null
  (clear + destroy). Same in 20261124 (0x18088e36a → 0x1808a37b0, `jne 0x1808a3826`).

**Hammer behaviour:** only the edited map's quick-hidden items go into the hidden "Quick Hidden …" sets; the
quick-hide sets themselves stay as they were (the port cleared them: wrong).

**Changed:** `features/quick-hide/quick-hide-sets.ts`: W = the active prefab's edit-root subtree
(`activePrefab`, `subtree`) when one is open, else the document; objects and component items (by mesh id) outside it
are dropped; the quick-hide state is no longer cleared. A type with items still makes its set even when nothing is
kept (Hammer's loop does). Left: `[I: R is the open prefab's own root, whose selection sets belong to the prefab map;
the browser keeps one set list per session]`: the browser has no per-prefab-map selection sets, so the sets are made
in the session's list. SELECTION.md §8.5 corrected.

**Tests:** `quick-hide-sets.test.ts`: quick hide stays after the command; with a prefab open only its content's
object and face are kept.

**Perf:** one subtree walk of the node list per command (a command, not per move).

## 5. Fullscreen layout persistence (features/workspace/fullscreen-layout.ts:11) — CLOSED

**Was:** "The dock arrangement is not persisted while the flag is on [I: whether CHammerMainWnd's settings save looks
at +0x608 was not traced; the browser keeps the arrangement from before]."

**Read:**
- `Cmd_ToggleFullscreenLayout` 0x180123410 (the toggle, as before).
- Import callers of `QMainWindow::saveState` / `restoreState`: the toggle, `CQBaseEditorWnd::vf47` 0x18148ecc0 (save:
  "geometry", vf 0x188, "state" = saveState, "screen", floating docks, then this->vf 0x198) and vf46 0x18148e180
  (load: restores "state").
- CQHammerMainWnd vtable 0x181e0cd78: +0x178 vf47 0x1801ce220 (base save, then PaneDockWidgets / MdiArea), +0x198
  **vf51 0x1801d6800**: writes "fullscreenLayout" = +0x608 and, when set, "preFullscreenState" = base64(+0x610);
  +0x190 **vf50 0x1801d6670**: reads "FullscreenLayout" (same key hash 0x6b4fee93) into +0x608, clears +0x610 and, when
  set, reads "preFullscreenState" into it.

**Hammer behaviour:** the flag survives a restart: the window comes back in the fullscreen layout (the saved "state"
is the docks-hidden one) and turning it off restores the arrangement from before.

**Changed:** `fullscreen-layout.ts` persists the flag (`hammer.fullscreenLayout`) on each toggle and
`restoreFullscreenLayout()` re-applies it; `components/Workspace.tsx` calls it after the arrangement is restored. The
arrangement (LAYOUT_KEY) and the toolbars keep their before-state while on (= "preFullscreenState"); the browser's
"state" is that arrangement plus the toggle's overlay (maximized session group, floating docks and toolbars hidden),
rebuilt by re-applying the toggle, because restoring a dock JSON would remount the views (browser-only, labelled).

**Tests:** none (dockview + localStorage in the browser; no node test harness for the workspace). tsc clean.
**Perf:** O(dock groups) once at start-up.

## 6. polyMake with n ≤ 0 (lib/mesh/stock-solids.ts:46) — NOT CLOSED (narrowed)

**Was:** "n ≤ 0: … out[0] is whatever the caller's buffer held [I: no points]".

**Read:** `polyMake` 0x180939dd0 (n ≤ 0: no loop; `out[0] = out[0]`, nothing written); `StockCylinder::CreatePolygons`
0x1809ed3b0 (count = min(sides, 512); `PolygonList_AddPolygon(buf, n)`, `(buf, −n)`, side quads for i < n);
`PolygonList_AddPolygon` 0x180ba91c0; `CMapMesh::InitializeFromPolygonGroup` 0x1809b4bd0 → `CHammerPolyMesh::CreateFace`
0x1808cb1f0 (refuses < 3 points); CQToolBlockUI `CreateGeometryOptions` 0x18026d5a0 (the sides QLineEdit has no
validator; the preview path is unclamped, BLOCK_TOOL.md §3).

**Result:** n = 0 gives only 0-point polygons, which CreateFace refuses: "no points" is exact. n < 0 (a negative
typed count in the preview) copies |n| points of the cylinder's uninitialized stack buffer (local_1828) into polygons
that CreateFace accepts: undefined data, not recoverable. The [I] is narrowed to that case.

## 7. Deformer bounds start (features/deformers/deformer-create.ts:9) — CLOSED

**Was:** "bounds start at ±32 [I: for an empty selection]".

**Read:** `0x1809dd200` stores ±32 into its min / max locals, then `FUN_18089e3f0(mgr, frame, &min, &max)` → the
active set's vf 0x168; `CObjectSelectionSet::vf45` 0x180933950 starts its own box with `FUN_18086d600` (min 0x7f7fffff,
max 0xff7fffff = ±FLT_MAX), unions each node's vf 0x2d8 box (`FUN_18086d920`, skipping a box with an inf / NaN
component), and **always** writes the result back. So the ±32 are dead stores. (The Auto-axis measurement uses the same
call.) Then size = max − min, each axis ≤ 1 → 1.

**Hammer behaviour:** a selection whose nodes give no bounds has min FLT_MAX, max −FLT_MAX: size 1 × 1 × 1.

**Changed:** `boundsIn` starts at ±FLT_MAX instead of returning ±32. **Tests:** `deformer-bounds.test.ts` (no bounds →
size [1, 1, 1]; with ±32 it was 64). **Perf:** none.

### 7b. Round 2: the creation maths in float (branch g21-deformer-float)

**Was:** `deformer-create.ts` computed the frame, bounds, size, origin and angles in double (vf91 as world points,
`boundsIn` dotting them with the frame) and wrote the angles with `toFixed(6)`.

**Read (hammer.dll 20261112, decompile + disassembly):**
- `0x1809dd200` (common creation). Auto (axis 0): `vf a0(first selected)` into local_128 (identity when the list is
  empty), `0x180bfa9b0` invert, a 4x4 with the row (0, 0, 0, 1) (xmm at 0x181e51…), `FUN_18089e3f0` → active set
  vf 0x168. Then (0x1809dd382..0x1809dd3d6) `d = |max − min|` (subss, andps 0x181e52170), `comiss d.x, d.y; ja` →
  eax = byte 0x18178d8c0 (4), `comiss d.x, d.z` else eax = byte 0x18178d8c1 (5), `comiss d.y, d.z`; `cmova ebx, eax`
  with ebx = byte 0x18178d8c2 (6). So `d.x > d.y ? (d.x > d.z ? 4 : 6) : (d.y > d.z ? 5 : 6)`.
  Jump table (0x1809dd3fc…0x1809dd6d2), rows of the 3x4 copied lane by lane: 1 / 4 the matrix as is (work plane
  +0x24..+0x50 / local_128); 2 / 5 `(m01, −m00, m02, m03)` per row (xorps 0x181e52190 sign mask); 3 / 6
  `(m02, m00, m01, m03)`; anything else keeps the identity local_188. Then ±32 dead stores, `0x180bfa9b0`, the 4x4,
  `FUN_18089e3f0`; `subss max − min; maxss …, 1.0f` (0x181e51bb4) → `FUN_1809ddb50` (SetSize); `+0x4ac == 1`:
  `(max + min) · 0.5f` (0x181e51b5c) else min; `0x180bfde00(M, x, y, z)` → `FUN_180a1f980` (SetOrigin through
  `FUN_180a21290` → `0x1809eb1a0`, a plain float store); `0x180bfc760` (MatrixAngles) → `FUN_180a1f9a0` →
  `FUN_180a21290` → `CMapPoint::vf18 0x1809eb1c0` (|a| < 0.001 → 0, yaw += 360 while negative) when they differ.
- `FUN_180924ce0` CWorkPlane::FromOriginAxes: +0x24 = rows `(x_i, y_i, z_i, o_i)`, z = X × Y by mulss / subss
  (0x180924dc3..0x180924e04): `(x1·y2 − x2·y1, x2·y0 − x0·y2, x0·y1 − x1·y0)`.
- `0x180bfa9b0` MatrixInvertTR (disassembly): transpose; row r translation `−((tz·i_r2 + ty·i_r1) + tx·i_r0)`; scaled
  by 1/s when `!(0.001f > |s − 1|)`, s = (m10² + m00²) + m20² (0x181e51ad4 = 0.001f; s = 0 → 1). Same as
  `invert34` (texture-projection/projection-math.ts).
- `CObjectSelectionSet::vf45 0x180933950`: `FUN_18086d600` empty box (0x7f7fffff / 0xff7fffff); per node vf 0x2d8
  (vf91) into a box; `FUN_18086d920` union when it returned true: skipped if any component has exponent 0xff,
  `b.min < a.min`, `a.max <= b.max && b.max != a.max`; written back always.
- `CMapNode::vf91 0x180850ec0`: `FUN_18086d820(+0x14c)` (valid: per axis min < max or min == max finite, max finite);
  `vf a0` (CMapPoint::GetLocalTransform 0x1809eb280 → 0x180bf51f0, angles + origin, no scale);
  `0x180bf88a0(M, frame)`; `0x180bfc8d0(T, +0x14c, +0x158)`.
- `0x180bfc8d0` (disassembly): `c = (max + min)·0.5f`, `e = max − c`, `C = 0x180bfde00(T, c)`,
  `E_r = (|e.y·T_r1| + |e.x·T_r0|) + |e.z·T_r2|`, out `C − E`, `E + C`. `0x180bfde00` → `0x180bfcfe0`:
  `(m3 + m1·y) + (m2·z + m0·x)` per row (blendps lane 3 = 1.0).
- `CMapMeshBase::vf91 0x1808ed9c0` → `FUN_1808f3140(mesh, M, &box, 0)`: `vf a0`, `0x180bf88a0(M, frame)`,
  `0x1808bfb10(polymesh, …, T)`: no position stream / count < 1 → zero boxes; else start from `0x1808d86e0`'s
  subdivided box through `0x180bfc8d0` when valid (`comiss max, min; jb`), else `T·p0`; then every point `T·p`
  (`minss` / `maxss`). Back in `FUN_1808f3140` (0x1808f31e2..): `c = (max + min)·0.5f`, `lo = c − 0.0005f`,
  `hi = c + 0.0005f` (0x18176e690), `max = maxss(maxss(max, lo), hi)`, `min = minss(minss(min, lo), hi)`.
- `FUN_18085eb20` (+0x14c): cleared by `FUN_18086d860`; vf188; per shown child (no instance target, vf 0x2e0 =
  `0x180089680` true) its vf91 in `vf 0xa8` = `CMapPoint::vf21 0x1809eb2a0` = `0x180bfa9b0(vf a0)`, `FUN_18086d920`;
  helpers vf 0x1e8; invalid → `FUN_18086da00(+0x14c, (0, 0, 0))`.
- `0x180a32760` (path deformer): `vf a0(deformer)` (the stored angles and origin), `FUN_18085eb20`, `w = +0x14c x
  extent` (≤ 1 → 1), `half_i = (m_i0·w)·0.5f`, nodes `o − half`, `o`, `half + o`.

**Changed:** new `features/helpers/node-bounds-f32.ts` (vf91 in float: CMapNode, CMapMeshBase, +0x14c, the box
helpers); `deformer-create.ts` (`workPlaneMatrixF`, `deformerFrameF`, `selectionBoundsF`, `autoAxisF`, all float;
angles `storeAnglesF(matrixAnglesF(M))` written with `f32String`, replacing `toFixed(6)`; path nodes from the stored
frame); `deformer-bounds.ts` (`nodeBoundsOf` replaces `nodePoints`); `deformer-commands.ts` (the call).

**Behaviour change:** a mesh that is flat on an axis now gets Hammer's ±0.0005 widening, so a flat quad at z = −4
gives origin z = −4.0005f (deformer-follow.test.ts updated). A rotated mesh in the frame gives the tight box of its
turned points (as before), a subdivided one starts from the turned subdivided box.

**Tests:** `deformer-bounds.test.ts`: box helpers (0x180bfc8d0 in float, inf skipped), the +0x24 cross (−0 kept),
pinned size / origin / angles for a 23° work plane on World Y (lattice and path, with the path nodes), and Local Z /
Auto on an entity at angles (10, 35, 5) (Auto → Local X, angles text `9.999999 35 4.999999`).

**Remaining, not exact (said plainly):**
- The path deformer's node spacing uses w = size.x; Hammer uses the x extent of the deformer's +0x14c after its bounds
  update (its lattice control points via CMapDeformer::vf188 0x1809db3d0 and its new children). The lattice point
  space after SetSize (FUN_180c286f0 / FUN_180c28610) was not reversed. `[I]` in the code.
- A mesh under an active deformer (FUN_1809dcac0, with the game setting FUN_18097c350) has its box mapped through the
  lattice (FUN_180c1f750). [D 2026-12-23] ported: deformers/lattice-box.ts, I_CLOSED_G24_GEOMETRY.md.
- A selected deformer uses CMapDeformer::vf91 0x1809db4b0 (its lattice control points) in Hammer; the port gives it
  CMapNode::vf91 rules.
- Inputs stay as the browser holds them: the work plane's X / Y and origin, node angles and origins are rounded to
  float on entry; a rotated or scaled mesh's polymesh positions come from `fromDisplay` (double) rounded to float;
  the subdivided box (`subdivisionBounds`) and the entity helper boxes are computed in double and rounded.
- Found, not touched: `lib/mesh/detach-faces.ts transformBox` sums the centre as `((R0·c0 + R1·c1) + R2·c2) + t`;
  0x180bfcfe0 is `(t + R1·c1) + (R2·c2 + R0·c0)`.

**Perf:** one command, O(selected nodes + their children); nothing per frame or per edit.

## Backup: locator Finish into a component set (features/locator/locator-tool.ts:123) — CLOSED

**Was:** "an object set takes the nodes [I: a component set ignores them]".

**Read:** `FUN_1803371a0` (Finish / Cancel) → `FUN_1808a3060(mgr, placed, 1, 1)`: vf 0x220, `FUN_180894790` (doc UI
refresh), mode 1 → vf 0xb8 clear then mode 2, vf 0x38, vf 0x228. vf 0x38 (slot 7) per set class (RTTI vtables):
CObjectSelectionSet 0x1809378a0; CPolyFaceSelectionSet 0x180923280, CPolyEdgeSelectionSet 0x180919e80,
CPolyVertexSelectionSet 0x180911f60: each takes, for every listed node that IsA CMapMesh (vf 0x770), all its faces /
edges / vertices, and recurses into the node's children (+0x1f8 count, FUN_180922ee0 / 0x180919cf0).

**Hammer behaviour:** the placed nodes are CMapLocator / CMapMeshLocator / CMapPathLocator (LOCATOR_TOOL.md §1), never
CMapMesh and childless when placed, so a component set ends empty: what `clearCurrentSelection` does. Comment only.

## Backups not taken
- `features/paths/path-nodes.ts:28` (selected node look): FUN_180826d40 draws the sphere 0xffffffff always; the
  selected look comes from render mode 0xb / FUN_180869780, not read through. Left.
- `features/decals/components/DecalBox.tsx:6`, `features/menus/menu-state.ts:75`: not started.

## Independent check, 2026-12-24

Branch recheck-g21. Every row was read again by a second person against hammer.dll 20261112; the addresses are the ones that
person read in this check. "Not read" names what the row cites and this check did not open.

| row | verdict | read |
| --- | --- | --- |
| 1 new document | holds | 0x18088d120, 0x18088d260, 0x1809936b0, 0x180097700, 0x18086eb20, 0x18086ec60, 0x180888220, 0x1801332a0 |
| 2 g_flConfigMaxCoord | holds | 0x18035f630; tier0's data 0x18039c40c, 0x1803378b0, 0x18039c408 (16384.0). Its writers were not looked for again |
| 3 collision hover cast | not closed on this branch; ported on the g27 / g28 branches (`physics-hover-world.ts`), not checked there | 0x18035f630 |
| 4 quick hide items | fixed (f66085e6): "Selection set from quick hide" makes its sets in the order the types were first hidden | 0x18088e180, 0x1808a37c0, 0x1801df660, 0x1809345e0, 0x180865260, 0x1808786a0, 0x18088e540, 0x18013ecf0, 0x18089dc60 |
| 5 fullscreen layout | holds | 0x180123410, 0x1801d6800, 0x1801d6670, 0x18148ecc0, 0x18148e180 (first part) |
| 6 polyMake | fixed (7da0743d): the ring's sines are tier0's floats; n = 0 holds; n < 0 stays not closed | 0x180939dd0, 0x1809ed3b0, 0x180ba91c0. Not read: 0x1809b4bd0, 0x1808cb1f0 |
| 7, 7b deformer creation | the maths holds; fixed (62878560): the children stand in selection order | 0x1809dd200, 0x180933950, 0x18086d920, 0x180850ec0, 0x180924ce0, 0x1808f3140, 0x1808bfb10, 0x18085eb20 (first part), 0x18089fd20, 0x18084f650, 0x180a32760 (first part). Not read: 0x18086d600, 0x1809ddb50 |
| Backup locator Finish | holds | 0x1803371a0, 0x1808a3060, 0x180923280, 0x180922ee0. Not read: 0x180919e80, 0x180911f60 |

§5: a dock opened while fullscreen is on is closed again by Hammer's restoreState (0x180123410): fixed in ef289e02. A dock *closed*
meanwhile, which restoreState opens again, stays closed in the browser.

Row 3 is answered in PHYSICS_TOOL.md §4.1; row 6 for n < 0 stays not closed: see I_CLOSED_G44_OLD_ROWS.md.
