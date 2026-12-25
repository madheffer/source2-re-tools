"""viewport_font.py: Hammer's viewport text glyphs, rasterised by GDI as CS2's materialsystem2 does (Windows only).

Writes web/src/data/viewport-font/courier-new-<tall>.json for tall 8..64 (docs/re/UI.md "Viewport text").
RenderView (hammer.dll 0x180184810) makes "Courier New" at tall = nViewportFontSize clamped to 8..64, weight
400 / 500 / 550 / 600 below 16 / 24 / 32 / else, flags 0x200 (outline 1). materialsystem2 CWin32Font:
  Create (0x180054c00): CreateFontA(tall, ..., weight, ..., NONANTIALIASED_QUALITY, "Courier New"), the DC's text
    align TA_UPDATECP, GetTextMetricsA; the font's height = tmHeight + 2 · outline.
  GetCharABCWidths (0x180055b00): GetCharABCWidthsW, then a −= outline, b += 2 · outline, c −= outline.
  GetCharRGBA (0x180055150): aliased, so MoveToEx(−a, 0) and ExtTextOutW of the one character, white on black,
    into the DIB; the texture (b × height) gets the DIB's pixels at [outline, b − outline) × [outline, height −
    outline), alpha from luminance; then the outline (ApplyOutlineToTexture) marks every empty texel next to a
    glyph texel (3 × 3) opaque black.
Each glyph is stored as its texture's glyph texels (the outline is drawn at run time): [a, b, c, rows] with a, b, c
already adjusted and rows the texture's height rows of b texels, as base64 of one bit per texel, rows padded to
whole bytes. Characters 32..126.

The other characters go to viewport-<tall>.bin (gzip of JSON), which the browser loads when a text has one:
CWin32Font::Create ends by giving the font manager the ranges 0..0x52f = the font itself and 0x530..0x10ffff =
Tahoma (0x180055043, 0x180055084), made at the same tall, weight and flags. Held: 0x7f..0x9f, every character Courier
New has up to 0x52f, every one Tahoma has from 0x530 to 0xffff, and each font's glyph for a character it lacks. What
Windows links in for those (Chinese, Japanese, Korean: a registry setting of the machine) is not held.
"""
import base64, ctypes as C, ctypes.wintypes as W, gzip, json, os, sys

OUTLINE = 1
OUT = os.path.join(os.path.dirname(__file__), "..", "..", "web", "src", "data", "viewport-font")
g = C.windll.gdi32


class TEXTMETRIC(C.Structure):
    _fields_ = [(n, W.LONG) for n in "tmHeight tmAscent tmDescent tmInternalLeading tmExternalLeading tmAveCharWidth "
                "tmMaxCharWidth tmWeight tmOverhang tmDigitizedAspectX tmDigitizedAspectY".split()] + \
               [("chars", C.c_char * 4), ("flags", C.c_byte * 5)]


class ABC(C.Structure):
    _fields_ = [("a", C.c_int), ("b", C.c_uint), ("c", C.c_int)]


class BITMAPINFOHEADER(C.Structure):
    _fields_ = [("biSize", W.DWORD), ("biWidth", W.LONG), ("biHeight", W.LONG), ("biPlanes", W.WORD),
                ("biBitCount", W.WORD), ("biCompression", W.DWORD), ("biSizeImage", W.DWORD),
                ("biXPelsPerMeter", W.LONG), ("biYPelsPerMeter", W.LONG), ("biClrUsed", W.DWORD),
                ("biClrImportant", W.DWORD)]


g.CreateFontA.restype = W.HFONT
g.CreateCompatibleDC.restype = W.HDC
g.SelectObject.argtypes = [W.HDC, W.HGDIOBJ]
g.CreateDIBSection.restype = W.HBITMAP
g.CreateDIBSection.argtypes = [W.HDC, C.c_void_p, W.UINT, C.POINTER(C.c_void_p), W.HANDLE, W.DWORD]
g.SetTextAlign.argtypes = [W.HDC, W.UINT]
g.GetTextMetricsA.argtypes = [W.HDC, C.c_void_p]
g.GetTextFaceA.argtypes = [W.HDC, C.c_int, C.c_char_p]
g.GetCharABCWidthsW.argtypes = [W.HDC, W.UINT, W.UINT, C.c_void_p]
g.SetBkColor.argtypes = g.SetTextColor.argtypes = [W.HDC, W.DWORD]
g.SetBkMode.argtypes = [W.HDC, C.c_int]
g.MoveToEx.argtypes = [W.HDC, C.c_int, C.c_int, C.c_void_p]
g.ExtTextOutW.argtypes = [W.HDC, C.c_int, C.c_int, W.UINT, C.c_void_p, C.c_wchar_p, W.UINT, C.c_void_p]


def weight_for(size):
    return 400 if size < 16 else 500 if size < 24 else 550 if size < 32 else 600


def font(tall, name=b"Courier New", chars=range(32, 127)):
    dc = g.CreateCompatibleDC(None)
    f = g.CreateFontA(tall, 0, 0, 0, weight_for(tall), 0, 0, 0, 0, 0, 0, 3, 0, name)
    g.SelectObject(dc, f)
    g.SetTextAlign(dc, 1)  # TA_UPDATECP (TA_LEFT | TA_TOP)
    tm = TEXTMETRIC()
    g.GetTextMetricsA(dc, C.byref(tm))
    height = tm.tmHeight + 2 * OUTLINE
    # one DIB as wide as the widest glyph texture, top-down 32-bit, as CWin32Font keeps
    wide = tm.tmMaxCharWidth * 2 + 2 * OUTLINE + 8
    bi = BITMAPINFOHEADER(C.sizeof(BITMAPINFOHEADER), wide, -height, 1, 32, 0, 0, 0, 0, 0, 0)
    bits = C.c_void_p()
    dib = g.CreateDIBSection(dc, C.byref(bi), 0, C.byref(bits), None, 0)
    g.SelectObject(dc, dib)
    buf = (C.c_uint8 * (wide * height * 4)).from_address(bits.value)
    face = C.create_string_buffer(64)
    g.GetTextFaceA(dc, 64, face)
    glyphs = {}
    for ch in chars:
        abc = ABC()
        g.GetCharABCWidthsW(dc, ch, ch, C.byref(abc))
        a, b, c = abc.a - OUTLINE, abc.b + 2 * OUTLINE, abc.c - OUTLINE
        C.memset(bits, 0, wide * height * 4)
        g.SetBkColor(dc, 0)
        g.SetTextColor(dc, 0xFFFFFF)
        g.SetBkMode(dc, 2)  # OPAQUE
        g.MoveToEx(dc, -a, 0, None)
        g.ExtTextOutW(dc, 0, 0, 0, None, C.c_wchar_p(chr(ch)), 1, None)
        g.SetBkMode(dc, 1)
        stride = (b + 7) // 8
        out = bytearray(stride * height)
        for j in range(OUTLINE, height - OUTLINE):
            for i in range(OUTLINE, b - OUTLINE):
                p = (j * wide + i) * 4
                lum = int(buf[p + 2] * 0.34 + buf[p + 1] * 0.55 + buf[p] * 0.11)  # BGRA: src[0] is blue
                if lum and ch != 9:
                    out[j * stride + (i >> 3)] |= 0x80 >> (i & 7)
        glyphs[ch] = [a, b, c, base64.b64encode(bytes(out)).decode()]
    return {"face": face.value.decode(), "tall": tall, "weight": tm.tmWeight, "height": height,
            "ascent": tm.tmAscent, "glyphs": glyphs}


COURIER_END, LACKS = 0x530, {"Courier New": 0x378, "Tahoma": 0xFFFE}


def covered(file, lo, hi):
    from fontTools.ttLib import TTFont
    return [c for c in sorted(TTFont(os.path.join(os.environ["WINDIR"], "Fonts", file)).getBestCmap()) if lo <= c < hi]


def more(tall):
    bold = "bd" if weight_for(tall) >= 600 else ""
    out = {}
    for name, file, chars in (("Courier New", "cour", list(range(0x7F, 0xA0)) + covered(f"cour{bold}.ttf", 0xA0, COURIER_END)),
                              ("Tahoma", "tahoma", covered(f"tahoma{bold}.ttf", COURIER_END, 0xFFFE))):
        d = font(tall, name.encode(), chars + [LACKS[name]])
        if d["face"] != name:
            sys.exit(f"tall {tall}: GDI chose {d['face']}, not {name}")
        out[file] = {"height": d["height"], "none": d["glyphs"].pop(LACKS[name]), "glyphs": d["glyphs"]}
    return out


def main():
    if sys.platform != "win32":
        sys.exit("viewport_font.py needs Windows GDI")
    os.makedirs(OUT, exist_ok=True)
    total = 0
    for tall in range(8, 65):
        d = font(tall)
        if d["face"] != "Courier New":
            sys.exit(f"tall {tall}: GDI chose {d['face']}, not Courier New")
        p = os.path.join(OUT, f"courier-new-{tall}.json")
        s = json.dumps(d, separators=(",", ":"))
        open(p, "w", newline="\n").write(s + "\n")
        total += len(s)
        z = gzip.compress(json.dumps(more(tall), separators=(",", ":")).encode(), 9, mtime=0)
        open(os.path.join(OUT, f"viewport-{tall}.bin"), "wb").write(z)
        total += len(z)
    print(f"viewport fonts: 57 sizes, {total} bytes -> {os.path.normpath(OUT)}")


if __name__ == "__main__":
    main()
