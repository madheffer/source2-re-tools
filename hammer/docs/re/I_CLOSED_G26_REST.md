# G26 [I] items, batch REST (2026-12-23)

The table and lists below are the first pass. **"Second check" at the end overrides them** (row 6 is not closed).

Closed by reading the binary; the port does what was read. Addresses are hammer.dll 20261112 unless another module is named.

| # | marker (at fdb4670d) | read | answer | port |
|---|---|---|---|---|
| 1 | PHYSICS_TOOL.md:208 the gizmo for pins only | 0x1803605f0, 0x180364370, 0x1803608a0, 0x1803621f0, 0x180362130, listener 0x181e379c8 (0x180362440, 0x1803626a0, 0x1803627e0, 0x1803628c0), snapper 0x181e37690, set vtable 0x181777258 (0x1809353d0, 0x180933760, 0x180933610, 0x180934600), 0x18087bb70 → 0x180b3c9b0, 0x180360170, 0x180361840, events 0x180360eb0, 0x180360540, 0x180360fb0 | the tool has its own set of the selected pins, always in the work plane's axes, with its own mode; a drag is "Move Pin" and the parents' physics runs while it lasts | the filter on the selection gizmo existed already, but used the selection tool's mode, space, undo text, clone and stamp. Now `physics/pin-gizmo.ts`, `PinGizmo.tsx`, `beginPinDrag`; with it, from the same functions: a selection change stops the simulation, a work plane change restarts it, the records are made at Start / Snapshot (they were made at the commit, so in the wrong order), and Activate's message counts status 0. `pin-gizmo.test.ts` |
| 2 | INSTANCES_OVERLAYS.md:384 the content of Create Prefab From Selection is stored prefab-local | 0x180880290 whole (disassembled), 0x18087f610 → 0x1808794d0, 0x18087cf50 (flags 4), CMapPrefab vtable 0x18177e800 vf21 0x1809eb2a0 → 0x180bfa9b0, 0x1809eb800 (0x41), 0x18089f310 → 0x18086d750, 0x18088efb0 (flags 3) | yes: the nodes are cloned into the prefab's world and moved by the inverse of the prefab's matrix | the content was right; three things in the same function were not: "centred" took the middle of the nodes' origins (Hammer: the selection's bounds centre), the prefab went under the first node's parent (Hammer: where new nodes go), and an emptied group or brush entity stayed. The last also holds for Delete and Cut (0x1808a0570 → 0x180880d70 → 0x18088efb0, 3). `edit/remove-node.ts`, `prefab-bake-math.ts` + tests |
| 3 | FAST_TEXTURE.md:272 the UV widget's parent chain ends at the popup, whose target is the tool | 0x18130c5f0, 0x18130be80 → 0x181305ea0 → 0x181306660 (insert at 0), all 31 callers of 0x18130be80, 0x180287cc0 whole, 0x18133ee20, 0x18148ca50, vf48 0x1801cdf86, 0x180126000, Activate 0x180137827, Deactivate 0x1801378a1, 0x18130c331 | no: the popup has no target. The chain goes on to the main window, which holds the tool proxy, the session's proxy and the app, newest first | the widget's own order is unchanged; `shellChain()` now has the active tool in front (tool keys work with a dock or toolbar focused), `propertyPopupChain()` ends with the same list (session and tool keys were dead there); a key a focused widget took is left alone (`use-keyboard.ts`) |
| 4 | FAST_TEXTURE.md:276 Drag and PickEdge fire together | command table 0x18028ae0d–0x18028c160 (every cmd+0x20 store), target vtable 0x181e271d8 slot 4 = 0x1800b0d80, 0x1813106c0, 0x18130f050, 0x18028e9c0, 0x18028ea20, 0x18028ea70 | they never do: flag 1 (normal mode) on Drag and the nudges, 2 (pick mode) on PickEdge and CancelPickEdge | `uv-bind-flags.ts`; a click in normal mode no longer clears the pins, Esc in normal mode reaches the tool's Cancel, pick mode neither drags nor nudges |
| 5 | FAST_TEXTURE.md:281 the viewport draw equals the face selection's | 0x1803302b0, 0x1803805a4, 0x18091f690, 0x1808fa040, 0x1808f94c0, 0x180b9b590, 0x180847b00, 0x1808479d0 | the outline does, the fill does not: its colour is 0 (alpha 0) | `MeshNode.tsx`: no selection fill while the tool is active |
| 6 | ASSETBROWSER.md:559 and `thumbnail-look.ts:6` how each shader weights the tint | the pixel programs of csgo_complex, vertexlitgeneric, generic, environment, environment_blend, foliage, character, weapon, effects, 3layer_parallax, 2way_blend, static_overlay, lightmappedgeneric, simple, unlitgeneric, eyeball (translated text, thumbsrv /shader, base and tint combos) | albedo = mix(a, a · tint, w). w is g_tTintMask.x with F_TINT_MASK, .y in csgo_generic, g_tHeight1.y in csgo_environment, 1 in the rest | `assets/thumbnail-tint.ts` (weights), `thumbnail-mask.ts` (the mask, read as stored floats), `thumbnail-look.ts` (F_NOTINT, g_vLayer1Tint), `lit-thumbnail.ts`; `thumbnail-tint.test.ts`, `lit-thumbnail.test.ts` |

## Confirmed

- INSTANCES_OVERLAYS.md:236 the layers draw in the order they are made: scenesystem 20261124 0x1801207b0, 0x180120db0,
  0x180121070, 0x180121150, 0x180121220, 0x1801212b0 → 0x180123800 (tail of the view's list), 0x1800f6539 (walks it from
  the head into one array). No code change.
- PAINT.md:612 the vf14 read's missing elements: zeros (0x1801955a0, 0x180195af0 → 0x180195d30, 0x180ce3d40). The port
  already stored (x, 0, 0, 0). No code change.
- ENTITIES.md:1144 the root an asset name counts from: the mod's folder. CAsset vf0 0x180057ad0 → 0x180093a90; the id is
  file id | 0xfff0000000000000 (assetsystem 20261124 0x18008e480, stored by 0x1800502d0). All 142,403 csgo and 1,630 core ids
  in the shipped tools_asset_info.bin files have the two top fields at "none". The port already stored that path.
- OVERLAYS_NAV_DETAIL.md:710 a detail prop material without types: nothing is drawn. 0x180b7fb70 → 0x1814b3400 → 0x1814afdf0 →
  0x1814b0990 looks the names up in a table that only scripts/detail_prop_types.vdata fills (0x1814ac210, 0x1814b2130).
- SHADERS.md:494 the time in a model thumbnail: the process clock at the moment it is drawn, as in the port. assetpreview
  0x180025f20, 0x1806c4810 (0x1806c4b08), 0x1806c6420; scenesystem 0x1800fc550, 0x18010070a, 0x1800e9750, 0x1800e8e40; client
  0x18120af26.
- DISPLACEMENT_TERRAIN.md:986 the dab's transform (full affine, only x and y used): 0x1809eb2a0, 0x180bfa9b0, 0x180bfde00 →
  0x180bfcfe0, 0x1803b87f0. Documentation only: the terrain tool is never made in CS2 and is not ported.
- DISPLACEMENT_TERRAIN.md:1116 the order terrain elements are updated in: 0x180ade8d0 → 0x180ae18a0, 0x180adfad0, 0x180adc990,
  0x180adbc30, 0x180addc90. Documentation only, not ported.

## Stale notes

- PHYSICS_TOOL.md:271 (a new pin's attribute order): read on 2026-12-16 already (`physics-pin-data.ts`,
  I_CLOSED_G22_CORE.md §3); the note had stayed.
- PAINT.md:604 and :611 the stream `name` (0x1815dcab0 "%s:%i"), :610 attribute 0x8e4d84a0, :613 0x1803529f0: answered
  and ported earlier; the notes had stayed.

## Narrowed

- INSTANCES_OVERLAYS.md:183 a prefab of the session's own map file: the paste check knows it for account maps
  (`paste-cycle.ts` `own`). A map outside the account has no content path in the browser (a browser limit). OpenReference
  itself was not read again here.
- PAINT.md:742 RED2 user data against the IMaterial2 getters: closed, see "Narrowed rows, continued".
- ENTITIES.md:1479 the map-variable link of a smart prop parameter: the mechanism and its key are read (0x180a8bca0,
  0x180a8bbe0, 0x180a8a340, 0x180a8ef40, 0x18140e130). Left: which attribute list a parameter's attribute is made in, which
  decides between the name and the path as the key. No code change (another session owns map variables).

## Not closed

- PHYSICS_TOOL.md hover cast with collision models shown: Hammer casts the whole document's physics world to the last
  hit. Left: every node's physics object outside a simulation, and Rubikon's hit order.
- PHYSICS_TOOL.md multi-part model with FLAG_MODEL_PART_CHILD as one body: needs Rubikon's bodies and joints per part.
- PHYSICS_TOOL.md the panel's pose combo: needs the model poses, which the port does not have. Not read here.
- BUILD_TONEMAP_MISC.md:400 the order of several volumes one undo restores: Hammer's rule is known (0x18152bcb0, last entry
  first). Left: the port's undo record is a node array and does not hold the order nor nodes recorded without a change.
- BUILD_TONEMAP_MISC.md:534 whether scenesystem draws an object that never got bounds: not read.

## Second check (2026-12-23)

Read again by a second agent, with callers and branches. hammer.dll 20261112 unless named.

| # | verdict | deciding addresses | what changed |
|---|---|---|---|
| 1 | holds, after fixes | 0x1801e0540, 0x1801e15e0, 0x1801e0930 (the same set selected again sends the event); 0x18035e1e0 → 0x1808a3620; 0x180ab4ae0; 0x180ab7580 → vphysics2 20261124 0x1801bcf70, 0x1801c0ff0 | selecting the same nodes again stops the simulation; Activate goes to Objects mode; records, undo and redo hold the running pose; a re-seated body keeps its velocity (it did) and an awake one its sleep time. `stores/editor/write-hooks.ts` |
| 2 | fixed; one part narrowed | 0x180887ef0, 0x1809f2560, 0x18088ad30 → 0x18087ec60, 0x18087e550, 0x18098fc40, 0x1808658a0, 0x180925a91, 0x180890580 | the flags of Delete and Cut are right. Missed: RemoveNode also takes the target of a last instance; IsGroup is true in six classes; the clipboard keeps such a target and a paste copies it; the prefab gets its instances' targets and node ids from 2; Convert / Replace swap every instance of the target. Narrowed: an instance inside a copied target (INSTANCES_OVERLAYS.md) |
| 3 | holds for the main window, fixed for the map view | 0x180178f90, 0x18017a680, 0x1801d6b40, 0x18130c820, 0x1813106c0, 0x180137827 | the map view's chain is hovered manipulator, tool, Camera, MapView; every matching modifier command begins |
| 4 | holds | 0x18028b71a (Drag), 0x18028bb5a ... 0x18028bd00 (nudges), 0x18028c0c3, 0x18028c14b, 0x1800b0d80, 0x18028e9c0, 0x18028ea20 | nothing |
| 5 | holds | 0x1803302b0 (the last argument is 0), 0x1808fa040, 0x18141e850 → 0x181440cb0 (selection_overlay.vmat), 0x180b9b590 | nothing. The blend state was not read out of the shader: the fill at alpha 46/255 being see-through shows it blends by alpha |
| 6 | **moved to narrowed** | the pixel and vertex programs of csgo_environment and csgo_environment_blend | the weights hold. Added: the first layer's colour adjustment (g_mTextureColorAdjust1, g_mTextureAdjust1); the mask is filtered instead of nearest; a mask that does not load makes no picture instead of a wrong one; see I_CLOSED_G28_VIEW.md |

Row 6 is narrowed because a thumbnail is still approximate: a blend material shows its first layer alone; csgo_liquid, refract,
water, decalmodulate, weapon_sticker, textile_layer and solidcolor were not read and tint everywhere; the light is a fitted
number, not the rig.

Confirmed rows:
- INSTANCES_OVERLAYS.md:236 holds: 0x180123800 with 0xffff appends; 0x1800f6510 follows the next links from the head, with no sort
  in the part that was read.
- PAINT.md:612 holds: 0x180195af0 zeroes the result, then copies min(count, 4).
- ENTITIES.md:1144 holds: 0x18008e480 stores the id | 0xfff0000000000000. The two root names stay [I]; nothing depends on them.
- OVERLAYS_NAV_DETAIL.md:710 holds: 0x1814b0990 adds nothing for a name that is not in the table.
- SHADERS.md:494 holds: client 0x1803ba840 looks the scene world up in a map used by the client's world and spawn group code
  (0x1803d2a20, "worldspawn"). That the preview scene is never put in it follows from this; it was not observed.
- DISPLACEMENT_TERRAIN.md:986 and :1116 hold as notes (0x1803b87f0; 0x180ae18a0, 0x180adfad0). Nothing is ported.

The stale, narrowed and "not closed" lists were not read again in the binary; no claim in them was found wrong. Not tried:
BUILD_TONEMAP_MISC.md:400 and :534.

Count: 5 closed rows hold (3 of them after fixes, 1 of these with a narrowed part), 7 confirmed, 4 narrowed (3 + row 6), 5 not
closed.

## Audit (2026-12-23)

**4 counted: 1, 3, 4, 5.** 2 and 6 are narrowed.

- **5 settled:** tools_selection_overlay's stored blend state is on, source SrcAlpha, destination InvSrcAlpha, add, and its pixel program
  returns the vertex colour. A fill with alpha 0 changes nothing. The second check had inferred this from how the fill looks.
## Narrowed rows, continued (2026-12-23)

- **Row 2, an instance inside a copied target: read and ported, with one deliberate difference.** Read 0x18087e550 to its end,
  0x18098c050 → 0x18098fc40 (`iVar4 < 2` → vf 0x1c8 AddChild), 0x180864c00, 0x18098fea0, 0x18098c0b0, 0x18092f420, 0x1808794d0,
  0x1808658a0, 0x1809292e0, 0x180617e00, 0x180618870. "Instances that name it" are the instances in a world whose `target`
  attribute is the node; a clone that has not joined is not counted, one that 0x18087e550 has put in the session is. Fewer
  than two: the target moves out of the session for good (undo brings it back only with the outer target), which loses content when the outer target
  lives on. The user decided against that (2026-12-24): the prefab's map gets what Hammer gives it, the session's map keeps its own
  node. Port `instances/prefab-target-moves.ts`; `prefab-target-moves.test.ts`, cases worked out from the decompiled steps.
- **Row 6, material thumbnails: still narrowed, but the fit is gone for most materials.** A tile is the material's own CS2 program on
  a plane (or its PreviewModel) under the model thumbnails' light: assetpreview 20261124 0x180025f20, 0x18001b230, 0x1806d04a0,
  0x1806d2590, 0x1806d1590, 0x1806da5a0, materialsystem2 0x18000b660. Blend materials show their layers in bands. Port
  `assets/material-plane.ts` (equal to the dll's code in unicorn, `material-plane.test.ts`), `models/material-thumbnail-render.ts`.
  Left (ASSETBROWSER.md §4.1): sky and cable tiles, the shaders the translator or WebGL2 does not take (customweapon,
  composite_inputs, customglove, customglove_preview, most weapons, ui) keep the fitted look; translucent tiles blend the encoded
  colour; no picture was compared, and Hammer's own caches disagree with each other (171 / 177 / 212 for reflectivity_30: the last two are from older builds, ASSETBROWSER.md §4.1).
- **PAINT.md:742, RED2 against the IMaterial2 getters: closed here, narrowed by the second check below.** The compiler's loop is read (resourcecompiler.dll 0x18010cad0,
  called at 0x180110fe9 from CompileResourceInternal): the chosen feature combo's attributes, evaluated. The getters evaluate
  the shipped programs' attributes (materialsystem2 0x18000e690), so the two are equal only while the .vmat was compiled
  against the same shader. Compared over 23,994 vmat_c (pixel and vertex programs): the VertexPaint names differ in 2. The
  port now answers from the shader (`paint/paint-attributes.ts`, `materials/shader-attributes.ts` with the vertex programs);
  `shader-attributes.test.ts`, values from the shipped vmat_c. The same table answers the smart prop filter, which threw for
  csgo_environment materials before (an expression over g_nUVSet1).
- **I_CLOSED_G26_HAM.md row 1 (the streams follow the materials): still narrowed, not worked on here.** Its four points in PAINT.md stand.

## Checked again (2026-12-24)

- **PAINT.md:742: narrowed (not counted), after a fix.** What is left is the last sentence.
  Read materialsystem2 0x18000cb40, 0x18000fa90, 0x18000e690, 0x18000fe60 and resourcecompiler
  0x18010cad0. RED2 for a shader CS2 does not ship was a rule of the port's own: Hammer loads error.vfx, which has no paint attribute, and the port does
  so now. The shader's value is written over the material's own (it was the other way round). All stages were read: no VertexPaint name outside
  the vertex programs (csgo_static_overlay's one also in the pixel program); the render state programs alone declare csgo_complex's `overlay` and csgo_beachfoam's
  `translucent`, now in the table. Not in the table: a shader an addon compiled itself [I: none at hand].
- **Row 2: holds, counted.** The placement rule and the loss were read again; the port's one difference, that the session keeps its
  node, is the user's decision.
- **Row 6: narrowed, as the row says.** The plane's 441 vertices with every stream were compared with the dll's; its one stream the port
  lacks has no reader (ASSETBROWSER.md §4.1). A preview model that fails to load no longer leaves its material on the GPU.

## Recheck (2026-12-24, branch recheck-g26)

Every address below was read again in this check. hammer.dll 20261112, the other modules 20261124.

| row | verdict | what decides it |
|---|---|---|
| INSTANCES_OVERLAYS.md:236 | holds | 0x180123800 has six callers and no pointer to it: 0x1801207b0, 0x180120db0, 0x180121070, 0x180121150, 0x180121220, 0x1801212b0. All pass 0xffff (append). 0x180123990 takes a free slot or a new one; the link order does not depend on the slot. The walk in 0x1800f6510 starts at the head +0x3490 (0x1800f69ca, 0x1800f776a). Its whole body was not read |
| ENTITIES.md:1144 | holds | 0x18008e480 ORs 0xfff0000000000000 into the id it stores; in 0x180093a90 a top field of 7 and a next field of 0x1ff mean "none", so neither adds to the path. 0x1800502d0 stores the id at +0x18. 0x180057ad0 was not read. The two root names stay unnamed |
| SHADERS.md:494 | holds | assetpreview 0x1806c4afd passes 3.4028235e38; scenesystem 0x1800fc550 then takes Plat_FloatTime into +0x1364. 0x1800e9750 takes the scene's time unless the view's +0x8a8 is not -1. Client 0x1803ba840 answers -1 for a world that is not in its table. That the preview's world is not in the table: see "Recheck, round two" |
| DISPLACEMENT_TERRAIN.md:986 | holds, note only | 0x1809eb2a0, 0x180bfa9b0, 0x180bfde00, 0x1803b87f0 to the falloff: 1 - min(1, d / R), times 0.1, capped at 1; erase writes 0; only layers with one float per sample |
| DISPLACEMENT_TERRAIN.md:1116 | holds, note only | 0x180ade8d0 (first part), 0x180ae18a0, 0x180adfad0, 0x180adc990, 0x180adf5c0 (first part): inputs first, rounds of ready records in list order. 0x180adbc30 and 0x180addc90 were seen as calls only |
| PAINT.md:742 | stayed narrowed; **closed in round two** | 0x18000fa30 evaluates the attributes of all seven program stages through 0x18000e690; 0x18000cb40 and 0x18000fd00 only in part. What is left is the row's own last sentence: a shader an addon compiled itself |
| BUILD_TONEMAP_MISC.md:534 | **closed** | see below. No code change |
| ENTITIES.md:1479 | **closed** | see below. No code change |
| `prefab-commands.ts` [I], Replace in other loaded maps | read; **open in the port** | see below |

**BUILD_TONEMAP_MISC.md:534.** The question was put wrongly: missing bounds do not hide a pick batch, a flag does. DrawSolidBox
0x181418eb0 passes `mode == 0x1f` to 0x18141cf60, which puts it in the batch key at +0x3c. 0x18143f990 copies the key into the batch, where
it is the byte +0x114 that skips the bounds (0x18143c9a0), and sets bit 0x1000000000000000 of the scene object's flags (+0x80) from the same
byte. scenesystem 0x1800d88d0 copies the flags to the cull entry. 0x1800f4ce0 ORs that bit into every render view's excluded flags (0x1800f5496 to
0x1800f54ef), and the walker drops the entry at 0x1800f079a, before the bounds test. Had only the bounds been missing, that would not be certain:
bit 0x20 sends an entry past the bounds test (0x1800f07d9 to 0x1800f0fd7) and SetBounds 0x1800d5410 clears it. Who sets bit 0x20 was
not found, and the answer does not need it.
For BUILD_TONEMAP_MISC.md (another branch's file): replace "so a pick batch never gets bounds [I: ...]" by "so a pick batch never gets bounds;
it is hidden by object flag 0x1000000000000000, set from the same byte by 0x18143f990 and excluded from every render view (WORKPLANE.md) [D]",
and in §"mode 0x1f draws nothing visible" change I to D.

**ENTITIES.md:1479.** A parameter's binding key is its **name**. The property domain asks the node's own list, vf0 of the interface at node +0xe8
(0x1808562f0), which appends the static attributes (vf 0xe8) and then the dynamic ones (vf 0x7b8 = slot 247). For CMapSmartProp slot 247 is
0x1809bdc20, which appends every parameter of +0x7e0 / +0x7e8. CToolAttrPropertyDomain vf4 0x1814a1670 pairs each attribute with the context
it asked, so its list pointer (+0x20) is node +0xe8. 0x180a8bca0 compares exactly that pointer and takes the attribute's vf1 as the key: for
CMapSmartPropParameter 0x180167910, the string at +0x28. Only attributes of an embedded list get a path name (0x18140e130).
The unmerged map variables (`claude/g25-with-g24`, `map-variables/node-attrs.ts` paramAttr) already look a parameter up by its name.
For ENTITIES.md: replace the [I] sentence by this. The section's "vf247 0x1809bdc10, vf248 0x1809bdda0" are 0x1809bdc20 and 0x1809bddb0 in 20261112.

**Replace Instance With Prefab in other loaded maps.** Read 0x180142b30, 0x18098f1f0, 0x180890580, 0x180861500, 0x180857eb0,
0x18088efb0, 0x18099bff0 and the start of 0x18099c070.
- The list is every CMapInstance (prefabs included) whose `target` attribute is the element. 0x180861500 passes "any world" (0, 0), so prefabs
  inside other loaded maps are in it.
- For each: a new CMapPrefab under the old one's parent, in the parent's world, at its origin and angles, then RemoveNode(old, 1). A parent that
  is null gives the active scope's node. All of it is one undo step, "Replace instance with prefab", and all new prefabs are selected.
- So Hammer changes the other maps in memory. They are modified afterwards, and the session's save writes them (INSTANCES_OVERLAYS.md,
  "A session's save and its modified state").
- Port design: for every map of `loadedPrefabMaps()` replace the CMapPrefab nodes whose `prefabKey(targetMapPath)` is the old one, ids from
  that map's own maximum, and write it with `setPrefabNodes`, which marks it modified.
- Why it is not ported: the step must be undone together with the document's. The document's undo record holds only the document's nodes, so an undo
  would leave the other maps changed and a later save would write them to disk. It needs an undo record that carries prefab maps. A second
  open question, a prefab replaced by the map it stands in, is answered in round two.
  `prefab-commands.ts` belongs to other branches, so nothing was edited. Ported since on g27-all (40b2245f, `prefab-replace.ts`); not checked here.

Not read in this check: rows 1 to 5, PAINT.md:612, OVERLAYS_NAV_DETAIL.md:710 (each has a second verdict above), and the rows without one:
the stale notes, INSTANCES_OVERLAYS.md:183 and the three PHYSICS_TOOL.md rows under "Not closed".
BUILD_TONEMAP_MISC.md:400 is row 4 of I_CLOSED_G26_HAM.md, checked there.

## Recheck, round two (2026-12-24, branch recheck-g26)

Addresses read by the same agent; hammer.dll 20261112, other modules 20261124.

| row | verdict | what decides it | port |
|---|---|---|---|
| INSTANCES_OVERLAYS.md:183 | **closed**, the port was wrong | below | e55aae47 |
| PAINT.md:742 | **closed** | below | 3663f3d1, and one server line for another branch |
| SHADERS.md:494 | **closed** | below | none needed |
| PHYSICS_TOOL.md hover cast | **closed on g27-all** | 0x18035e860, 0x18035f630, 0x18035f2b0; vphysics2 0x180064f80 → 0x1801f42f0, sorted by 0x1801e7370 | compared: `physics-hover.ts`, `physics-hover-world.ts` of g27-all do the same |
| PHYSICS_TOOL.md multi-part model | **closed on g27-all**, one fix | 0x180ab32d0, 0x180ab6470, 0x18086a820, 0x18086a7c0, 0x1810b6360, 0x1810b8950; calls and scale of 0x180ab7580 only | `patches/recheck-g26-ragdoll-pose-on-g27-all.patch` |
| PHYSICS_TOOL.md pose combo | **closed on g27-all** | 0x180362d00, 0x1803628e0, 0x1807fd240 (first part), 0x1802a0c50, 0x1802a08b0, 0x1802a0460, 0x180363510, 0x180361b00 | compared: `initial-pose.ts`, `InitialPose.tsx`, `bone-pose-edit.ts` of g27-all do the same. The sampling behind 0x1810bc0c0 was not read |
| the stale notes | hold | 0x1815dcab0 (start only), 0x1803529f0, 0x180b38a60, 0x180b38bd0, 0x1801955a0, 0x180195d30; 0x8e4d84a0 is the hash of `VertexPaintUIAlphaBlendFactor` (computed) | none |
| a prefab of the map it stands in | **settled**, the port was wrong | below | `instances/prefab-cycle.ts` |

**INSTANCES_OVERLAYS.md:183.** CMapDoc_PasteNodes 0x18088ad30 leaves out a root whose target (0x18098f1f0) is reached by 0x1808667c0. A prefab in
the clipboard has no target: clone 0x18085ff20 → 0x18085f930 → vf123; CMapPrefab's 0x180991fa0 goes on to 0x180984590, not to CMapInstance's
0x18098a6f0, which alone copies the target; the constructor 0x180990560 leaves +0x558 at -1. So a prefab paste is never refused, and each
prefab has its own copy of its map (0x18097fc00, 0x18097e0e0). The port refused a prefab of the open prefab's map or of the session's own map
with "Cannot paste an instance inside of itself.". For INSTANCES_OVERLAYS.md §2.1 (other branches' file): replace "Prefabs: ... share it" by
"Prefabs: never refused; the clipboard's copy has no target (0x180991fa0)".

**A prefab of the map it stands in.** Hammer does not refuse the path. SetTargetMapPath 0x18099bff0 / 0x18099c070 refuses only the path it has. LoadTargetMap
0x18099a200 asks 0x180997390 whether the path is the document's own file (+0x6a0) or the targetMapPath of a prefab around it, and then opens
maps/error.vmap. CS2 ships none, so nothing is drawn. The port drew such a prefab several levels deep and its box grew through 64 nestings.
`instances/prefab-cycle.ts` is on this branch; its use is the patch, which needs this branch and g27-all. One difference: an error map
that holds itself is not loaded without end.

**PAINT.md:742.** 0x18000cb40 copies the vmat_c's parameters and attributes and the shader's name. 0x18000fd00 / 0x18000fe60 build each mode (0x180012ce0),
follow the shader's own fallback one level (+0x358), and take error.vfx when that fails; 0x18000e690 writes the attributes. Where the
programs come from: 0x1800bdb60 looks for `shaders/vfx/<name>.ini` along GAME. Without one, `<name>_pc_50_*.vcs` is looked up along GAME (0x1800a7880,
0x1800bd6c0), so an addon's own programs are found. An .ini in a VPK names that VPK. A loose .ini names only the first folder of its path, where the
programs are not, which gives error.vfx. So a shader compiled by an addon has the values its compiler wrote into the vmat_c. The port takes them when
/matinfo says `addonShader`. No addon here has a .vcs, so no real one was tried.
thumbsrv answers it since 2026-12-25 (`AddonShader.cs`): the addon's `shaders/vfx/<name>.ini`, else, for a name without an .ini in csgo's or
core's shaders_pc_dir.vpk (all 237 of Valve's have one there), its `<name>_pc_50_features.vcs`.

**SHADERS.md:494.** The client's table 0x1823b65a8 is filled in one place, 0x1803d2a20 (insert 0x180394a60): the key is a spawn group's world id, the value a world the
client has scenesystem make at that moment (0x1800e7830). Removal 0x1803d1c40, clear 0x1803b5650, constructor 0x18006b710. A preview's world is
made elsewhere, so it can not be in the table: -1, and the time is Plat_FloatTime. For SHADERS.md §7.11 (other branches' file): add this in place of "It was not observed".

**Physics hover.** The first hit that is no mapbuilder.nodraw face decides (0x18035ed08 to 0x18035ed30): a node behind it is never hovered. With collision models shown
the cast ends at the last view hit; hits come by fraction, then entries before exits, exits and fractions of 0 or less are dropped, and nodes that
can not simulate are passed over. The code on this branch and on master hovers a prop through a wall; g27-all does not.

**The simulated pose object.** 0x180ab6470 names the bodies in bone order, then the bones the old object named. A body no bone is named after is left out; 0x18086a820 with every
name is only for an object without a model. g27-all wrote the name of such a body (also an empty one) into the map's `boneNames`.
