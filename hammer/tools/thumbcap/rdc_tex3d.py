import os
import renderdoc as rd
out = os.environ["RDC_OUT"]
log = open(os.path.join(out, "tex3d.txt"), "w")
try:
    cap = rd.OpenCaptureFile(); cap.OpenFile(os.environ["RDC_IN"], "", None)
    res, c = cap.OpenCapture(rd.ReplayOptions(), None)
    c.SetFrameEvent(508, True)
    for t in c.GetTextures():
        if t.depth > 1 or t.arraysize > 1 and t.width == 256:
            log.write("tex %s %dx%dx%d arr %d mips %d fmt %s\n" % (t.resourceId, t.width, t.height, t.depth, t.arraysize, t.mips, t.format.Name()))
            if t.depth == 240:
                for (x, y, z) in ((20,20,100),(19,19,99),(20,20,20),(19,19,19),(0,0,0),(0,0,80),(20,20,180),(39,39,239)):
                    v = c.PickPixel(t.resourceId, x, y, rd.Subresource(0, z, 0), rd.CompType.Float)
                    log.write("  px %d %d %d = %s\n" % (x, y, z, list(v.floatValue)))
                data = c.GetTextureData(t.resourceId, rd.Subresource(0, 0, 0))
                open(os.path.join(out, "lpv_gpu.bc6"), "wb").write(data)
                log.write("  bytes %d\n" % len(data))
    log.flush()
except Exception:
    import traceback; log.write(traceback.format_exc())
log.close()
