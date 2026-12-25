# Items closed on branch g28-rest (2026-12-24)

hammer.dll 20261112 unless a file is named. One row per item: marker, what was read, the answer, the port's change.

## Closed

| marker | read | answer | port |
| --- | --- | --- | --- |
| Weapon materials without a program (17 textures) | csgo_weapon.vfx, the F_STICKERS programs: every read of `g_tStickerN`, `g_tNormalRoughnessStickerN`, `g_tSfxMaskStickerN`, `g_tGlitterNormalStickerN`, `g_tHoloSpectrumStickerN` and `g_tStickerScratches`; tokens searched in every DLL: StickerPreviewForceOn 0xd9970a7 (modeldoc_editor 20261124 0x180085db0, 0x18009d260), FrostState 0xc7f65bac, RainExposureToSkyWetness 0xf592812, sticker0wear 0xf86ee6a2 (client 20261124 0x180828420, 0x180c99960, 0x180d43450, 0x180e6dcd0, 0x180cb9a20: the writes) | Each read is inside `if (g_bEnableStickerN != 0)`; the refracting and preview combos read `enabled or g_bStickerPreviewForceOn`, an attribute only ModelDoc's Sticker Markup Preview sets. The scratches also need a wear over 0, the frost sparkles g_vFrostState, the droplets g_flRainExposureToSkyWetness, which only the client writes, on scene objects of game entities. A slot at 0 cannot change the image. The 28 souvenir crates have three stickers on and read 17: they fit without the cubemap fog's cube (browser-only, `sampler-plan.ts`) | `lib/cs2-shader/dead-blocks.ts`, `materials/live-slots.ts`: only when a program does not fit the texture units, the reads in blocks that never run with the material's constants are dropped and the plan is made again; tests `live-slots.test.ts`, `live-blocks.test.ts` |
| `ch2_painted_plaster_blend_01a` / `_01b` refused with 17 textures | csgo_environment_blend.vfx, the program of F_BLEND_EFFECTS_2, F_DETAIL_NORMAL, F_ENABLE_LAYER_3, F_SHARED_COLOR_OVERLAY, F_USE_NEW_BLENDING in both view systems, the text around each sampler | Three of its textures are never read: the detail normal of layer 1 (01a) or 2 (01b), whose `g_fDetailTextureNormalContrast` the material sets to 0; layer 3's normal, whose combine and replace strengths for normal and roughness are all 0; the wave texture, behind `g_bWetness` = `(F_WETNESS==1) ? 1 : 0`. 15 are left, the fog cube among them | the same; `fold.ts` folds a level query of a constant texture |
| ENTITIES.md §16.2 item 3: the key filter tries `origin` only | 0x18010cfc0, iterator 0x18140dac0 / 0x18140d460 / 0x18140dd50 / 0x18140d8c0, node table 0x1808562f0; builders 0x180861b30, 0x1808f4b60, 0x1809b1460, 0x180904a50, 0x18092c850, 0x18098e970, 0x180998470, 0x1809ce390, 0x1809ec6a0, 0x1809ef940, 0x180819250, 0x1808250b0, 0x180a0e6e0, 0x1809dccd0, 0x180a2c020, 0x180a30230; game data rows 0x180835180 / 0x18083fa70 / 0x18083b1b0; prefab variables 0x1809975f0 / 0x18099c930; smart prop parameters 0x1809bdc20; projection targets 0x180907140 | Runs only when no keyvalue matched. All attributes in registration order, structs depth first with `/` in the name, matched by the name path only; the last match fills the row. A game data node lists every key of its class, with "" for a key it lacks | `entities/node-attr-tables.ts`, `node-attrs.ts`, `report-sources.ts`, `entity-report.ts` |
| Entity Report: remaining builders | 0x180a32c20, 0x180a638e0, 0x180a95c40, 0x180aa7f30, 0x180b71340, 0x180ba6d10, 0x180b20340, 0x180b14570, 0x180b39e90, 0x180bce900, 0x180810390 | Path deformers, saved cameras, workplane markers, cordons, locators, proxies, group proxies (`TargetGroup` = the target's id, -1 without one, 0x180b14940), physics pins and nav links list their own attributes | `node-attr-tables.ts`, `node-attrs-special.ts` |
| Entity Report: arrays and node references | 0x18140d460, 0x1809a8710, 0x1809c5290, 0x180b6e7e0, 0x180a76650, 0x180b6f450 | An array gives no pair; each element carries the array's name, so the paths are `physicsIncludedDetailLayers/physicsIncludedDetailLayers` and `shapeReferences/shapeReferences/referenceName`, `targetReferenceID`, `targetNodeID` (0 unresolved) | the same |
| Entity Report: asset filter widget | 0x180107e90 (vf 0x80, then its vf 0x48 and 0x40), AB:0x18006e4c0, 0x18006f040, 0x18006efd0, 0x18006efe0, 0x18006f560, 0x18006f740, 0x18006f960 | The embedded picker of the Active Material dock with Remove shown; it takes assets of its four types only | `assets/components/EmbeddedAssetPicker.tsx`, `embedded-picker.ts` |
| Entity Report: hidden | 0x18010cfc0 (+0x370), 0x1808a4ac0 | A node is left out when it is not shown (its own hide, one above it, quick hide, a hidden set) or a node of its instance / prefab path is not | `report-sources.ts` `reportHidden` |
| Entity Report: Source File without a class | 0x18010d593..5a5 | Without a GD class the newest key's value is appended | `entity-report.ts` |
| OVERLAYS_NAV_DETAIL.md 826: Height Blend is not in the overlay tool's panel | panel 0x1802a3030, slots 0x180087c70 cases 0x19 / 0x1a / 0x1b, 0x1803b4cb0, 0x1803b5050, 0x1803b4ef0, 0x180cdc0a0, 0x180cdc1d0, enable rule 0x1803b32a0 and its callers 0x1803af0d0, 0x1803b2d70, 0x1803b1340, 0x1803af340 | Subdivision and Height Blend Offset need `OverlayHeightBlendEnabled` and `VertexPaintHeightBlend`; the same function greys the Color, Shading and Normal widgets by a third attribute (0xee009e98). No shader of the game sets the first or the third, so all of them are grey with the game's materials | `static-overlays/overlay-enable.ts`, `overlay-height.ts`, `hooks/use-panel-enabled.ts`, `components/HeightBlendGroup.tsx`, `OverlayToolPanel.tsx`, `overlay-brush-node.ts` `withHeightBlend`; test `overlay-height.test.ts` |
| Cloth chain table: a cell holding an array or a table (I_CLOSED_G24.md "Narrowed") | modeldoc_editor 20261124 0x180ab04f0 (whole), 0x180ab2680; tier0 0x1801249e0, 0x180124ab0 | The cell's text is KV3 text with its header line, loaded with LoadKV3 (generic): any value may come out. Type 7 (a blob) is not edited. A text that does not load makes the cell null in Hammer, without a message; not ported, since a typing mistake would lose the array: the cell keeps its value | `modeldoc/node-widgets/cloth-chain.ts` `loadKv3Text`; test `cloth-chain.test.ts` |
| MODELDOC.md 447 (now 471): drag of the outliner's rows and its list nodes | modeldoc_editor 20261124 0x1800f7770, 0x1800f8c90, 0x1800f8880, 0x1800f8720, 0x1800f7cc0, 0x1800f7e80, 0x1805f3c00, 0x1805e4290, 0x1805f22a0, 0x1805f25f0, 0x1805f7470, 0x1805f73b0, 0x1805f7530, 0x180244390, 0x1802444c0 | MODELDOC_OUTLINER.md "Drag and drop" | `outliner-drop.ts`, `outliner-order.ts` |
| the same: the compiled outliner's categories | 0x18013df30, 0x18013be00, 0x18013c240, 0x18013bad0, 0x18013c6f0 (flags), 0x18024b4d0 | Only categories drag, above or below a top-level category; the order of names goes to session +0xf48 | `compiled-category-order.ts` |
| the same: does a filter's own expansion mark the settings | 0x180a5b770, 0x180a5b5d0, 0x180a5baf0 | No: the tree's signals are blocked; the port never marked them | none |
| DOCUMENT.md 702: datamodel vf 0x3f8 | vtable 0x1816c4648, 0x1805bfa00 | symbol to string, "" for none | none |

## Confirmed

- ASSETBROWSER.md 425 (a drop in face mode, 0x18017f770) holds. The other ASSETBROWSER.md rows are the thumbnails of branch i-items-g28-view.
  DOCUMENT.md 515 (0x180128600: runs the autosave manager 0x181497950 and logs the time) needs nothing in the port; its vtable-name rows
  have no caller that works on a map node, so there is nothing to port behind them.

- Entity Report, order of keys after a load: the binary loader (CDmSerializerBinary vf6 0x180614fb0 -> 0x1806188b0 -> 0x180617f70) and the
  text loader (0x1806110b0 / 0x180610e80) read the attributes in file order and add each with 0x1805c70f0, which puts it at the head of the
  list (element +0x48). The later passes 0x1805c7350 / 0x1805c7800 only set flags. So the walk is last in the file first, which the port has.

- The "Not reached" rows of I_CLOSED_G24_GEOMETRY.md, looked up on 2026-12-24. Answered since on their own rows, each marker gone from its
  document: MESH.md 3389 (Fill Hole's enable rule, 68127946), 3677 (display space, fec3cc3f), 2349 (scales, 02089154), 3298 (stream conflicts,
  d47251f8); OVERLAYS_NAV_DETAIL.md 282 (226d34d1), 701 (7652e2cd); SKYBOX.md 247 and 265 (a24cc49a); APP.md 131 (its two rows are [D]);
  DISPLACEMENT_TERRAIN.md 883-884 (never read). The bodies behind them were not read again here.

## Not closed

- **Session switch, five mesh tools** (`session-switch.ts:24`; 0x180137890, 0x180137350): every other tool is done (SESSIONS.md §3.1).
  Bridge, Bevel, Face Bevel, Thicken and Mesh Projection followed when g27-all was merged (2026-12-24).
- **A parent's local box over deformed children** (`helpers/node-local-box.ts` `boundsPoints`; 0x18085eb20, 0x180850ec0, 0x180864c00,
  0x180866bc0, 0x18098e630): the box takes each child's GetBounds, a mesh's under its active deformer's lattice, and nothing of a
  child that is an instance target. The port used the undeformed vertices for the gizmo box and pivot points, framing, the lasso and
  Trace Down of a group or entity. Fixed on top of g27-all's `localBoxF`
  (2026-12-24; test `helpers/local-box-children.test.ts`).
- **Entity Report, Animation Events** (0x18010cbf0): ported 2026-12-24 with its own backend route `/modelevents`, and the summary
  line (0x18010b590) as Hammer builds it; ENTITIES.md §16.3 item 5.
- **ModelDoc, what marks the settings** (MODELDOC.md 471): the autosave (0x180bb75a0), the Export dialog (0x180203590) and the import of old
  .vmdl files (0x1802025b0) are whole features the port does not have; their mark comes with them.

Still open [O]: the 28 souvenir crate materials with three stickers on read 17 textures, so they draw without the cubemap fog (the sampler plan's
rule), which a map with an env_cubemap_fog shows.
