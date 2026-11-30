import os
import renderdoc as rd
out = os.environ["RDC_OUT"]
log = open(os.path.join(out, "bc1.txt"), "w")
try:
    cap = rd.OpenCaptureFile(); cap.OpenFile(os.environ["RDC_IN"], "", None)
    res, c = cap.OpenCapture(rd.ReplayOptions(), None)
    c.SetFrameEvent(508, True)
    for t in c.GetTextures():
        if t.width == 512 and t.height == 512 and t.mips == 8:
            log.write("tex %s %s\n" % (t.resourceId, t.format.Name()))
            for (x, y, m) in ((0,0,0),(1,0,0),(5,7,0),(256,256,0),(100,300,0),(0,0,1),(128,128,1),(64,64,2)):
                for ct in (rd.CompType.Float, rd.CompType.UNormSRGB, rd.CompType.UNorm):
                    v = c.PickPixel(t.resourceId, x, y, rd.Subresource(m, 0, 0), ct)
                    log.write("  %d %d mip%d %s = %s\n" % (x, y, m, ct, [round(f, 6) for f in v.floatValue]))
except Exception:
    import traceback; log.write(traceback.format_exc())
log.close()
