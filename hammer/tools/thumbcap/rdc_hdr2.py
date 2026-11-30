# list draws into the HDR forward target and dump that target (256x256 of RGBA16F) after the last such draw
import os
import renderdoc as rd
src = os.environ["RDC_IN"]; out = os.environ["RDC_OUT"]
log = open(os.path.join(out, "hdr.txt"), "w")
try:
    cap = rd.OpenCaptureFile(); cap.OpenFile(src, "", None)
    res, c = cap.OpenCapture(rd.ReplayOptions(), None)
    texs = {t.resourceId: t for t in c.GetTextures()}; names = {r.resourceId: r.name for r in c.GetResources()}; sd = c.GetStructuredFile()
    hits = []
    def walk(acts):
        for a in acts:
            if a.flags & rd.ActionFlags.Drawcall:
                for o in a.outputs:
                    if o != rd.ResourceId.Null() and o in texs and "R16G16B16A16" in texs[o].format.Name() and texs[o].width == 1280: hits.append((a.eventId, o, a.numIndices))
            walk(a.children)
    walk(c.GetRootActions())
    log.write("hdr draws %s\n" % hits)
    # the first full-res HDR target draw with many indices = the lit pass
    lit = [h for h in hits if h[2] > 6]
    ev, o, n = lit[-1] if lit else hits[0]
    c.SetFrameEvent(ev, True)
    data = c.GetTextureData(o, rd.Subresource(0, 0, 0))
    rows = b"".join(data[y * 1280 * 8: y * 1280 * 8 + 256 * 8] for y in range(256))
    open(os.path.join(out, "hdr256.raw"), "wb").write(rows)
    log.write("dumped event %d %s\n" % (ev, names.get(o)))
except Exception:
    import traceback; log.write(traceback.format_exc())
log.close()
