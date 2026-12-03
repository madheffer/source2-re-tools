"""qt_font.py: the metrics of Hammer's Qt application font, from GDI as Qt 5.15.2's Windows font engine reads them.

Writes web/src/data/qt-font/ms-shell-dlg-2-11.json (docs/re/REPEAT_COMMAND.md "Command History pane", font).
toolframework2.dll 0x18052a700 (called from 0x1800478d3) sets QApplication::setFont(QApplication::font() with
setPointSizeF(8.25)) unless the command line has the switch hashed 0xf57528b6. QApplication::font() is
QWindowsFontDatabase::systemDefaultFont (Qt 5: GetStockObject(DEFAULT_GUI_FONT), "MS Shell Dlg" → "MS Shell Dlg 2").
8.25 pt at 96 dpi is 11 px, so Qt creates the LOGFONT with lfHeight -11 (QWindowsFontDatabase::fontDefToLOGFONT).
QWindowsFontEngine: ascent = tmAscent, descent = tmDescent, QFontMetrics::height = ascent + descent; advances
are the hinted integer widths (GetCharWidthI → here GetCharWidth32W per character). Characters 32..126.
"""
import ctypes as C, ctypes.wintypes as W, json, os

OUT = os.path.join(os.path.dirname(__file__), "..", "..", "web", "src", "data", "qt-font")
g = C.windll.gdi32


class TEXTMETRIC(C.Structure):
    _fields_ = [(n, W.LONG) for n in "tmHeight tmAscent tmDescent tmInternalLeading tmExternalLeading tmAveCharWidth "
                "tmMaxCharWidth tmWeight tmOverhang tmDigitizedAspectX tmDigitizedAspectY".split()] + \
               [("chars", C.c_wchar * 4), ("flags", C.c_byte * 5)]


class LOGFONTW(C.Structure):
    _fields_ = [(n, W.LONG) for n in "lfHeight lfWidth lfEscapement lfOrientation lfWeight".split()] + \
               [(n, C.c_byte) for n in "lfItalic lfUnderline lfStrikeOut lfCharSet lfOutPrecision lfClipPrecision "
                "lfQuality lfPitchAndFamily".split()] + [("lfFaceName", C.c_wchar * 32)]


def main():
    dc = g.CreateCompatibleDC(None)
    # the stock GUI font names the family Qt starts from
    lf = LOGFONTW()
    g.GetObjectW(g.GetStockObject(17), C.sizeof(lf), C.byref(lf))  # DEFAULT_GUI_FONT
    face = "MS Shell Dlg 2" if lf.lfFaceName == "MS Shell Dlg" else lf.lfFaceName
    q = LOGFONTW(lfHeight=-11, lfWeight=400, lfCharSet=1, lfOutPrecision=0, lfQuality=0, lfFaceName=face)
    f = g.CreateFontIndirectW(C.byref(q))
    g.SelectObject(dc, f)
    tm = TEXTMETRIC()
    g.GetTextMetricsW(dc, C.byref(tm))
    real = C.create_unicode_buffer(64)
    g.GetTextFaceW(dc, 64, real)
    w = (C.c_int * 95)()
    g.GetCharWidth32W(dc, 32, 126, w)
    os.makedirs(OUT, exist_ok=True)
    out = {"family": face, "gdiFace": real.value, "pixelSize": 11, "ascent": tm.tmAscent, "descent": tm.tmDescent,
           "first": 32, "advances": list(w)}
    with open(os.path.join(OUT, "ms-shell-dlg-2-11.json"), "w") as fh:
        json.dump(out, fh, separators=(",", ":"))
    print(out)


main()
