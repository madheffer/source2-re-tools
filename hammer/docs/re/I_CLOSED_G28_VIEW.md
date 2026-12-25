# G28 [I] items, batch VIEW (2026-12-24)

Branch `i-items-g28-view`, from 642dce19. Line numbers are those of 642dce19. Modules are the 20261124 builds, except hammer.dll
(20261112 addresses).

## Closed

| # | marker | read | answer | port |
|---|---|---|---|---|
| 2 (E26) | UI.md "viewport text", `viewport/gdi-font.ts` | materialsystem2 0x180060830, 0x180061580, 0x18004aba0, 0x180054c00 (0x180055043, 0x180055084), 0x1800476f0, 0x18004f2b0, 0x180060200, 0x180060290, 0x180061760; tier0 0x18000a630; hammer 0x18143c7d0 | text is UTF-8; 0..0x52f come from the view's font, 0x530 and up from Tahoma; the centred / right offsets 0x180061760 are used by no text these files draw (point_worldtext uses them: WORLD_TEXT.md §3, `world-text/text-layout.ts:35`); a label is culled by its box | `viewport-font.ts`, `viewport-font-data.ts`, `data/viewport-font/*.bin` (made by `tools/re/viewport_font.py`), `ScreenText.tsx`, `EntityNames.tsx`. Two leftovers: "Not closed" |
| 3 (E2) | SHADERS.md §7.6, `materials/engine-buffers.ts` | scenesystem 0x18011ced0, 0x18011f6e0, 0x1800e8e40, 0x180053cb0, 0x1800c0954, 0x1800e9648..0x1800e9732, 0x1800e9750, 0x1800c3b40, 0x1800c3c10, 0x1800c3c70, 0x1800e8500, 0x1800eae80, 0x1801a5c00 | 0x110 the clip plane (0, 0, 0, -0); 0x190 the view angles in radians; 0x1e0 the morph atlas size, 2048 x 2048; 0x210 1 / target size and view / target size; 0x230 the matrix of 0x000 | `engine-buffers.ts`; `engine-buffers.test.ts` |

## Confirmed

| # | marker | read | answer |
|---|---|---|---|
| 4 (E21) | ASSETBROWSER.md §4.2 a cloth model's bounds | assetpreview 0x1806c6420, 0x1806cda30, 0x1806cc5d0, 0x18069f000, 0x1806a3e20, 0x1806a8310, 0x1806a8dd0, 0x1806a9359, 0x18057ee00, 0x1806a9ff0 | the framing pose never reads the cloth (instance +0x3e0), and its update is skipped. Without a sequence the bounds are those of the bind pose, as ported |

## Not closed

| # | marker | read | port change | what is left | what a mapper sees |
|---|---|---|---|---|---|
| 1 | ASSETBROWSER.md §4.1 material thumbnails | assetpreview 0x180025f20, 0x180025860, 0x180025a50, 0x18001b230, 0x1806c4810, 0x1806c2b00, 0x1806c33c0, 0x1806d2200, 0x1806d3a80, 0x1806d2490, 0x1806cb700, 0x1806d2736, 0x1806d3571..0x1806d3737, 0x1806d2ce6, 0x1806d2a7a, 0x1806c0d99..0x1806c1059, 0x1806ced80, 0x1806d4030, 0x1806d41c0, 0x1806c6760, 0x1807039d0, 0x180706820; scenesystem 0x180155aa0, 0x1801557e0; materialsystem2 0x180016090, 0x1800a59f0, 0x1800a5e90, 0x18009a760..0x18009ba50; assetsystem 0x18006ccf0, 0x18006e580, 0x180061ab0, 0x18006ced0 | sky, ui and decal tiles; screen-space programs; texture arrays past 16 samplers; draw-time combo rules; `time`, `random`, `exists`; a linear HDR target with the post curve; redraw on a new fingerprint. Shipped materials that keep the fitted look: 1,847 of 12,995 before, 308 after | see "Row 1" | see "Row 1" |
| 5 (E11) | `map-lights/light-binning.ts:7` 64 barn lights | scenesystem 0x1801b2450, 0x18019dd14, 0x1801a9aa1..0x1801a9b11, 0x1801cc930, 0x1801a9e70, 0x18019df0b, 0x1801a7fd0, 0x1804a2230, 0x1804a8450 | **the old note was wrong**: the engine does not upload every record, it takes 315 a view. One block holds 136 (was 64); a map with more draws from three, 315 (LIGHTS.md §1) | which lights go when more than 315 are near the view: the port tests a bounding sphere, the engine the box; the sun takes one of the 315 places in both, but the engine's sort could cut it and the port keeps it; the tool scenes (PET, thumbnails) stop at 136 | nothing up to 315 lights in view; above it, a different far light may be missing at the edge of the view |
| 6 (HAM 9) | `viewport/scene-render-modes.ts:18` an addon's hammer_asset_tag_visualizations.txt | hammer 0x180a9db60, 0x180a9d980, 0x180a9e4a0, 0x180a9e620, 0x180b9b1a0, 0x181437b00, 0x1801ed5a0 | none | see "Row 6" | an addon that ships this file has no Asset Tag View row, and the view is magenta where Hammer shows the tags' colours |

### Row 1, what is left

- **Cable tiles** (8 materials): Hammer draws `particles/dev/dev_cables_preview.vpcf` with the material (0x18001b230, 0x1806c6760).
  That is particle code, which another session owns. The tile keeps the fitted look.
- **Expressions with `$NAME`, `ATTRIBUTE[hash]` or `lerp` over them** (197 materials): answered on the branch particle-float-inputs; not done
  twice here.
- **csgo_weapon** (62 materials with more than 16 textures): with texture arrays the browser's shader compiler does not finish (awp.vmat: 160, 246
  and 312 s, then the GPU process dies). They keep the fitted look (`materials/cs2-view.ts` `packs`).
- **Glove previews with pattern paint** (11 materials): glove_driver_knit_argyle_green drew all black. The cause was not found; they keep the
  fitted look.
- csgo_glass with `DamageSize` (9 materials) and 21 single materials, most of them dev shaders, keep the fitted look.
- 168 more materials name a texture that CS2 does not ship. They draw with their own program (water_falling02.vmat was looked at); what
  Hammer shows for the missing texture was not read.
- service_medal_2015/glass.vmat drew all black. Whether that is right is not known.
- csgo_decalmodulate in the decal mode (26 materials): closed 2026-12-25, the decal's cube over the gray plane (ASSETBROWSER.md §4.1). Mode 2 (hash
  0x98bed7f6) is not ported; no shipped shader or material has an attribute of that hash.
- The cull state of the ui quad (0x1806ced80) was not read. The quad is drawn from both sides.
- Why the post_processing_volume of the thumbnail map does not apply: read 2026-12-25, no tool scene reads one (PET_LIGHTING.md §6).
- Edges of tiles with a translucent draw resolve as a plain average where Hammer weights the samples: only silhouette edges differ.
- The fingerprint is made of the CRC-32s of the compiled files, not the asset system's own number. It changes when they do.
- The shared thumbsrv has to be built and restarted for the draw-time rules and `/fingerprint`. Until then such tiles stay as before.

- A thumbnail takes the full-screen gamma at its default, 2.2, which changes nothing (`materials/fullscreen-gamma.ts`). Hammer's own tiles
  would take the saved `r_fullscreen_gamma` of the machine that drew them; which pipeline attribute reaches assetpreview was not read [O].

### Row 2 and 4, leftovers

- A character that neither font has (Chinese, Japanese, Korean) is drawn as the font's box; Windows links another font, by machine.
  Characters above 0xffff are Tahoma's box.
- In 17 of the 57 font sizes (not the default 14) Tahoma's cells are stretched; the sampler filter of the stretch was not read [I].
- Whether the picture of a cloth model moves in its first 0.2 s [O]: the preview's physics world steps (0x1806c6617..0x1806c6714), and
  vphysics2 was not read. The port draws the bind pose.

### Row 6, what the file holds (ported since: I_CLOSED_G26_HAM.md, round two, row 9)

Loader 0x180a9db60, KV3 "tag_visualizations", an array of `name` (default ""), `fallback_color` (default bytes 80 80 80 ff),
`match_all_rejected_assets` (default false), `rejected_color` (default bytes ff 80 80 ff) and `tags`, an array of `tag` and `color` (default bytes 00 00 00 ff).
With `match_all_rejected_assets`, every tag of the asset system whose +0x70 is set goes in first with the rejected colour. The first entry is
the current one. A lookup (0x180a9d980, 0x180a9e4a0) walks the entry's list **from the last to the first** and takes the colour of the first
tag the asset has; none: the fallback; no entry, or an entry with an empty list: ff 00 ff. A scene object gets the colour when it has exactly one material (0x180b9b1a0), which every object of a map mesh has (0x180b9a300).

At the time of this list it was not ported, because three things were missing, not only the file: `/gametext` serves files under scripts/ only, and this one lies in the
root; the port knows the automatic asset tags, not the tags a user gives an asset (their storage was not read), so a list with
such a tag would show wrong colours; and the shared materials take no colour per object besides the tint. No file of this name is in the CS2
install, in the loose files of its csgo_addons or in the 281 workshop packages on this machine.

## Second reading (2026-12-24, another agent, after the merge of bugcheck-all 9994cbdc)

| # | verdict | read again |
|---|---|---|
| 2 | holds; the leftovers above stay | the addresses of the row and hammer 0x18143c7d0 |
| 3 | holds | the addresses of the row (0x1801a5c00 skimmed), 0x1801a6ee1 the writer of +0x850 |
| 4 | holds for the framing | assetpreview 0x1806a8dd0, 0x1806a9359, 0x18057ee00, 0x18069f000; parts of 0x1806cda30, 0x1806cc5d0. That the "simulate" argument is 0 was not seen |
| 1 | not closed is right; what is ported holds where it was read | materialsystem2 all but 0x1800a5e90's callee 0x1800c7f90; assetpreview 0x18001b230, 0x180025a50, 0x1806d4030, 0x1806d41c0, 0x1806d37a0, 0x1806d2736, 0x1806d3571.., 0x1806c0d99.., 0x1806ced80, 0x1807068ab; scenesystem 0x1801557e0. Of 0x1806c4810 only the start and the list of its calls |
| 5 | not closed is right; fixed: the order read the colour without the light style, and a black light took a place | the addresses of the row, 0x18019fe30 up to the shadow terms |
| 6 | not closed is right; an empty tag list gives ff 00 ff | hammer 0x180a9db60, 0x180a9d980, 0x180a9e4a0, 0x180a9e620, 0x180b9b1a0 |

Also fixed: a tile's fingerprint was asked after its draw, so an asset compiled meanwhile kept its old picture; the texture arrays of a program
were not freed when one of them failed. Not checked by the second reader: any picture (CS2 was running).

## Where to check (lines after the merge of master 8fe00b0f and bugcheck-all 0428a87c)

| # | address | file:line |
|---|---|---|
| 2 | hammer 0x18143c7d0, materialsystem2 0x180060200 | `features/viewport/viewport-font.ts:42`; used at `features/viewport/components/ScreenText.tsx:51`, `features/view-toggles/components/EntityNames.tsx:86` |
| 2 | materialsystem2 0x180060830 | `features/viewport/viewport-font.ts:37` |
| 2 | 0x1800476f0, 0x18004f2b0 (Tahoma from 0x530), the box | `features/viewport/gdi-font.ts:28`, `:93` |
| 3 | 0x110, 0x230 | `features/materials/engine-buffers.ts:113`, `:111` |
| 3 | 0x190, 0x1e0, 0x210 | `features/materials/engine-buffers.ts:147`, `:148`, `:151` |
| 4 | assetpreview 0x1806a8dd0, 0x1806a9359 | `docs/re/ASSETBROWSER.md:674`; `tools/thumbsrv/ModelFrame.cs` (unchanged) |
| 5 | scenesystem 0x1801a9aa1, 0x1801a9e70 | `features/map-lights/light-select.ts` `MAX_VIEW_LIGHTS`, `lightKeys`, `keptLights`; `lib/cs2-shader/barn-blocks.ts:9`; `features/map-lights/lighting-images.ts:62` |
| 1 | assetpreview 0x18001b230 (the kind of tile) | `features/models/material-thumbnail-render.ts:107` |
| 1 | assetpreview 0x1806c0d99, 0x1806ced80 (the ui quad) | `features/models/material-thumb-modes.ts:52` |
| 1 | assetpreview 0x1806c4810 and the post step | `features/models/thumb-post.ts:74` |
| 1 | materialsystem2 0x180016090, 0x1800a59f0 (draw-time rules) | `lib/vfx/combos.ts` `resolveDynamics` |
| 1 | materialsystem2 0x18009b720 (SrgbLinearToGamma) | `lib/vfx/vfx-expr.ts:82` |

## Closed on 2026-12-25

- **No sky in thumbnails** (THUMBNAIL_LIGHTING.md §6.1): the rig's map hides its env_sky (`visbility`, node 50, flag 1); toolscenenodes 0x1802ed1f0,
  0x1802eef20, 0x18020b3e0, 0x1802eee80, 0x18020dc50, 0x1801b5ea0, 0x1807c1350.
- **Which rig a thumbnail takes** (ASSETBROWSER.md §4.2): assetpreview 0x18001b230 (0x18001b366 a model: 1, 0x18001b43c a material: 2), 0x180025860, 0x180024030.
- **Caches that disagree** (ASSETBROWSER.md §4.1): written by older builds; the SQLite version in the file's header.
- **Editor sprites' tiles** (ASSETBROWSER.md §4.1): a point geometry shader over a triangle list, undefined in Direct3D 11; measured on two drivers.
- **The fallback look and blend materials** (ASSETBROWSER.md §4.1): no shipped blend, liquid, refract or water material comes to it.
- **Particle Editor, a camera drag over the preview model** (PARTICLES.md): pet 0x1803de6c0, 0x1803c6350, 0x180407010, 0x1803df5a0, 0x1803f6dc0, 0x1803f5290.
- **Particle decals and the probe volume** (PET_LIGHTING.md §9c): client 0x180b1e660, 0x180b7f300, meshsystem 0x180011140, scenesystem 0x1800d4be0, 0x180077340.
