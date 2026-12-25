# Mixed-resolution particles (2026-12-25)

Branch `mixed-resolution`. client.dll, particles.dll, scenesystem.dll 20261124; hammer.dll 20261112 addresses. Nothing here has been seen in a browser unless the
commit log says so.

## Closed

| # | marker | read | answer | port |
|---|---|---|---|---|
| 1 | PARTICLE_RENDER.md "[O] Mixed resolution" | client 0x1811dd410, 0x18120aa80, 0x1811e4c10, 0x1811e6920, 0x1811e4e10, 0x1811e3a60, 0x1811e5280, 0x1811e8fb0, 0x1811ef150, 0x1811f70b0, 0x181202c70, 0x1811e6690; particles 0x1802be8d0, 0x1802c9e70; spritecard, mboitfinal, mboit_mixed_combine, downsample_depth | the views use the moment-based passes, not `bilateral_upsample`; near renderers at half size | `features/mboit` |
| 2 | PET_LIGHTING.md §8 "which layer a sprite draws in" [O] | particles 0x1802be8d0 | corrected: near half size, beyond 500 units full size | `mixed-layers.ts` |

| 3 | which translucents take part | client 0x1811f2e40, 0x1811f35f0, 0x1811e80d0, 0x1811e6690, 0x1811d94f0, 0x1811d7300, 0x1811d1510, 0x18121b0e0, 0x1811f5b40, 0x1811f5d80; particles 0x18001d26c, 0x1802be8d0; the combos of every shader in the 20261124 VPKs; hammer 0x18085f635, 0x1809a35d0 | every translucent object whose shader has the mode ToolsVis (corrected below); table in PARTICLE_RENDER.md §5.3 | `mboit/surface-twins.ts`, `decals/translucent-faces.ts` |
| 4 | is the path on in Hammer | client 0x18120aa80; the three attribute hashes in all DLLs; hammer 0x18017493b, 0x1801773f0; the cfg files | yes: nothing Hammer runs with changes a default | - |
| 5 | Overdraw, orthographic views | client 0x181204b40; hammer 0x180173d60 | both have the passes | `overBlend`, `moment-pass.ts` |

## Not closed

| what | why |
|---|---|
| the farthest sample in the depth resolve | WebGL reads no multisampled depth |
| C_OP_RenderProjected on translucent surfaces | draws there before the passes; needs a second object per decal |
| the exposure meter's second draw | sorted translucents, not the passes |
| pictures | nothing compared with Hammer |

## Independent check (2026-12-25)

A second reader read the functions again, before these notes. client, scenesystem, materialsystem2, particles 20261124; hammer 0x180173d60 (20261112).

| claim | result | evidence |
|---|---|---|
| every translucent object goes into the passes | **wrong** | the layers' mode is ToolsVis (client 0x181204b40, 0x18120515e; view flags hammer 0x180173d60, scenesystem 0x18011cda0 / 0x18011ce80). A shader without it is skipped (materialsystem2 0x18000b8d0, 0x180037400; scenesystem 0x180080d00) |
| csgo_refract shows a tint of the image's top left corner | **wrong** | its modes are CsgoForward and Refractions: no layer of a tool view draws it. Core's refract too. No shipped material uses csgo_refract, one uses refract |
| tools_generic, tools_textured_unlit are in the passes | **wrong** | mode ToolsUtil only: "ToolsUtil Translucent" (0x1811dd410), own blend, after the composite and the overlay particles. 7 translucent shipped materials |
| Mod2x, Multiply, ModThenAdd show practically nothing | confirmed | csgo_unlitgeneric has ToolsVis; its rule clears D_MBOIT_* outside blend modes 1 and 4; its states multiply targets cleared to 0 (0x18121ce90). One shipped material: c4_compass_arrow (Multiply) |
| csgo_beachfoam alone on a pixel is very bright | confirmed | it adds and writes no alpha, so A stays 0 and mboitfinal divides by 1e-5; its ToolsVis program has no D_MBOIT_*. No shipped material uses it |
| composite: C (1 - e^-B0) / (A + 1e-5), 1 when the hidden part is >= 0.9999, One / InvSrcAlpha, all channels, no depth test | confirmed | mboitfinal's program and state |
| the path is on in Hammer's views | confirmed | 0x18120aa80; r_csgo_mboit 1 (0x180124260) |
| formats, sizes, clear values 0 | confirmed | 0x1811f70b0, 0x18121ce90 |
| overestimation 0.01, bias 5e-6, ln of the view's near and far | confirmed | 0x180124500, 0x180124310, 0x181203044..0x181203066 (view +0x30, +0x34) |
| half size within 500 units, full size beyond, 8 slices | confirmed | particles 0x1802be8d0 |
| order: overlays, sky, decals, passes, water, decals on translucents, overlay particles, bloom | confirmed | 0x1811dd410 |
| drawing the water first and the composite over it gives the same image | not settled | the order was read, the water program's own composite was not read again. Settled since: it does not, see SHADERS.md §7.10 |
| fog in both passes, the farthest-sample depth, the static flag, which code sets the translucent flag | not settled | not read again |
| pictures | not settled | the base game's thumbnail cache holds no material of these shaders, and CS2 was running |

Found on the way, not changed: lit views draw CsgoForward programs where Hammer has ToolsVis with mode 0 (the same colours but for HighlightDeprecated), and an opaque material whose shader
has no ToolsVis (solidcolor, visualize_nav) still shows (TOOLS_VIS.md "Tool scenes").
Both, and the rows above that were not read again: see I_CLOSED_G32_TOOLSVIS_LIT.md (the colours are not the same under Static and area lights).
