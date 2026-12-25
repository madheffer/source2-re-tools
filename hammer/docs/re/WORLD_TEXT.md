# World texts: point_worldtext

How Hammer draws the text of `point_worldtext` entities, and the port in `web/src/features/world-text/`. Builds:
hammer.dll 20261112 (Ghidra), client.dll, materialsystem2.dll, scenesystem.dll 20261124. Marks as elsewhere: [D] read in the
decompile, [I] inferred.

## 1. hammer.dll: the helper [D]

- FGD (`game/core/base.fgd`): `externalhelper( ToolObjects/point_worldtext )`, a `CExternalHelper` (vtable 0x181755058). It holds
  a tool object that client.dll makes by that name.
- 0x1807f9070 (vf12 / 13 / 15: spawn, key change, transform change) builds a KeyValues with 0x1808365e0: `origin`, `angles` and
  every key the entity has, as strings, and hands it to the tool object. A key the entity lacks is not passed, so the
  default is client.dll's (§2), not the FGD's. No scales.
- vf2 0x1807f9120 draws it in every view with the top of the matrix stack (an instance's copies draw one each). There is no
  test of the view type, the draw mode or the selection, and no selection tint. It is not picked (vf61 0x1807f9330).
- The view's flags: `SetupRenderLayers` 0x180173d60 sets `renderopaque` from CMapView +0xcf and `rendertranslucent` from +0xd0
  in every mode; the constructor 0x18016d3b0 sets both to 1 and only the cubemap render (0x180183a70) writes them again. So the
  texts draw in the 2D views and in 3d Wire too. Draw mode 0 sets `directlighting` 0 and an ambient of (1, 1, 1, 1).

## 2. client.dll: CPointWorldTextPreviewer [D]

Vtable 0x181c72cb0, factory 0x180bae770. Keys, parsed by 0x180bf1700:

| key | default | read as |
| --- | --- | --- |
| `message` | "" | `\\`, `\n`, `\r`, `\t` unescaped, `\` + other = other, a last `\` is dropped; at most 511 bytes of UTF-8, and the half of a character the cut leaves is one "?" (tier0 V_UTF8ToUChar32 0x180030dc0, as for U+FDD0..FDEF and U+nFFFE / nFFFF) |
| `enabled` | 1 | false: the object is hidden |
| `fullbright` | 0 | material (below) |
| `color` | 0 0 0 255 | split at spaces (0x1819bdcd0): 4 numbers rgba, 3 rgb with alpha 255, else the default 0x1822a9f68 |
| `world_units_per_pixel` | 0.25 | |
| `font_size` | 20 | the font's `tall`: (int) clamped to 1 … 255 (0x180bd35d0) |
| `font_name` | Arial Black | |
| `justify_horizontal` | 0 | 0 left, 1 centre, other right |
| `justify_vertical` | 0 | 0 bottom, 1 centre, other top |
| `reorient_mode` | 0 | 1: turns about the world's Z to the camera |
| `depth_render_offset` | 0.125 | along the text's own Z, always applied |
| `draw_background` | 0 | not in the FGD, as the rest of the background's keys, but read when the entity has it |
| `background_material_name` | dev/point_worldtext_default_background.vmat | |
| `background_border_width`, `_height` | 0 | world units |
| `background_world_to_uv` | 0.02 | |

- Materials (0x180be0300), `dev/point_worldtext_` + `default` / `translucent` / `fullbright` / `translucent_fullbright` + `.vmat`:
  translucent when alpha < 255, fullbright by the key. They are in core's root, not under `materials/`. All are generic.vfx with
  F_RENDER_BACKFACES and a dynamic `g_tColor` = "fontTexture"; the opaque ones are F_ALPHA_TEST at 0.5.
- Object flags (0x180bf1cb0): IS_OPAQUE or IS_TRANSLUCENT; CAST_SHADOWS_ENABLED (1 << 38) is never set: texts cast no shadow.
  Tint = the colour, alpha / 255.
- The box (0x180bce260), W x H the measured size (§3), s = world_units_per_pixel, b = the border with a background:
  offX = W·s·(0 | −0.5 | −1) + (b.w | 0 | −b.w), offY = H·s·(0 | −0.5 | −1) + (b.h | 0 | −b.h).
- Drawing (0x180bad350). A glyph pixel (px, py) is at (px·s + offX, H·s + offY − py·s, 0), normal (0, 0, −1), tangent
  (1, 0, 0, 1). The transform is the object's, then moved by depth_render_offset along its Z (matrix column 2). With
  reorient_mode 1 the object is first turned about the world's Z through its origin by
  atan2(camera − origin) − atan2(its Z), both in the XY plane. A 2D view's camera stands half its depth range (56755.84) behind
  the plane through the world origin (hammer 0x180171540): `viewport/gizmo-plane.ts` `hammerEye`.
- The background is drawn right before the glyphs: nine quads, the middle and a ring, round the extent of the glyph
  quads. Corner i is at extent corner C[i] plus border · B[i] (tables 0x181c72f50, 0x181c72e30), uv = background_world_to_uv · (x, y).
- The quads' triangles are (0, 1, 2) (0, 2, 3): the scene system's index buffer 6, "manyquads" (scenesystem 0x1800c07e0), from
  the top left clockwise as read. The reader sees back faces, whose normal the program turns over: the side that is read
  is the lit one.

## 3. materialsystem2.dll: the font [D]

- The font (0x180054c00): `CreateFontA(tall, 0, 0, 0, 400, …, ANSI_CHARSET, …, NONANTIALIASED_QUALITY, 0, name)`; the previewer asks for
  no flags. `tall` is the cell height; the glyphs are one bit. Characters from U+0530 are Tahoma's. GDI replaces a font that is
  not installed.
- Widths: `GetCharABCWidthsW` (0x180055990), kept as signed char, short, signed char.
- Measured size (0x18004ac20): the widest line's sum of A + B + C, rounded up, x tmHeight per line. '&' is left out; control characters
  count.
- Layout (0x1800603d0, 0x180060830): in a 640 x 480 screen mapped onto the measured size, one unit in from the left and the
  top: W / 640 and H / 480 pixels. Centred and right-aligned lines are placed by the extent of the glyph quads of a first pass.
  A line's own width (0x180061760) leaves '&' out unless it ends the text, though '&' is drawn. '\r' is skipped, control
  characters advance nothing, characters up to a space make no quad.
- A glyph (0x180055130) is its B x tmHeight cell. The cells are on 1024 x 1024 RGBA8888 pages with a pixel between them
  (0x18004fa90), cleared to transparent white, with one mip (0x180088910): bilinear, and rough when seen from afar, as in Hammer.

## 4. The port

| file | what |
| --- | --- |
| `world-text-props.ts` | the keys (§2) |
| `text-layout.ts` | measure and layout (§3) |
| `text-geometry.ts` | box, glyph quads, background, draw matrix (§2) |
| `font-glyphs.ts` | a font's glyphs from the server, 128 characters a request |
| `glyph-atlas.ts` | the pages, one set for all views |
| `built-text.ts` | one node's text, built once for all views; layouts are kept, so a drag lays nothing out |
| `text-looks.ts`, `text-streams.ts` | the four materials' own CS2 programs with a page as `g_tColor`; the vertex streams |
| `text-batches.ts` | one view's draws |
| `components/WorldTexts.tsx` | mounted by Scene in every view; the list follows the edit trail (`TrailItems`) |

- **Glyphs come from the asset server**: `GET /fontglyphs?font=&tall=&block=` (`tools/thumbsrv/FontGlyphs.cs`) makes the same GDI calls.
  A browser cannot draw GDI's one-bit glyphs itself. Only a Windows server has GDI and Arial Black: another answers 404, the
  console says so, and the texts are not drawn (no other font stands in). A mapper's machine draws a font only they have
  installed; the server draws what GDI replaces it with there.
- **Batches** (browser-only): opaque texts that do not turn and have no background are merged per material and page, in world space.
  The others are objects of their own, so that translucent ones sort and turning ones follow the camera.
- In the views drawn without CS2 programs (3d Wire, 2D wireframe) a lit text draws with its unlit twin (`fullbright`) in the forward
  mode: an ambient of 1 without direct light is the colour as it is.
- **The run before the sky** (`materials/draw-runs.ts`): opaque CS2 draws of one mesh wait to be joined, and the last run was
  drawn when three.js reached the sky, whose hook had set the depth range to 1..1 by then. What was in it lay behind everything.
  The texts showed it first, since theirs is the last material. A tail mesh before the sky now ends the run.

- **An opaque text with a background** [D 2026-12-24]: the layer "Static Opaque Forward" (client 0x1811de9fe) has flags 0x100, no bit 0,
  so FUN_1800ed4c0 runs the batch sort 0x18010c950, whose compare 0x1801112a0 takes the address of the object's class first. The text's
  class lies in client.dll, a mesh's in another DLL: the texts draw before or after all meshes, as the DLLs were loaded that day. The port
  draws them after. The sky follows and covers the background where nothing lies behind it (no depth written). No CS2 FGD key
  sets a background.
- Cost: docs/PERFORMANCE.md "World texts".

## 5. Open

- Not compared side by side with a running Hammer.
