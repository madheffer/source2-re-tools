# For a capture: every action writing a B8G8R8A8 target (the post pass); dump the last one's 256x256 as raw BGRA
import os, struct
import renderdoc as rd
src = os.environ["RDC_IN"]; out = os.environ["RDC_OUT"]
log = open(out + ".txt", "w")
try:
    cap = rd.OpenCaptureFile(); cap.OpenFile(src, "", None)
    res, c = cap.OpenCapture(rd.ReplayOptions(), None)
    texs = {t.resourceId: t for t in c.GetTextures()}
    names = {r.resourceId: r.name for r in c.GetResources()}
    hits = []
    def walk(acts):
        for a in acts:
            if a.flags & rd.ActionFlags.Drawcall:
                for o in a.outputs:
                    if o != rd.ResourceId.Null() and "B8G8R8A8" in texs[o].format.Name(): hits.append((a.eventId, o))
            walk(a.children)
    walk(c.GetRootActions())
    log.write("bgra draws %s\n" % [h[0] for h in hits])
    ev, o = hits[-1]
    c.SetFrameEvent(ev, True)
    data = c.GetTextureData(o, rd.Subresource(0, 0, 0))
    w = texs[o].width
    rows = b"".join(data[y * w * 4: y * w * 4 + 256 * 4] for y in range(256))
    open(out + ".bgra", "wb").write(rows)
    log.write("event %d %s %dx%d\n" % (ev, names.get(o), w, texs[o].height))
except Exception:
    import traceback; log.write(traceback.format_exc())
log.close()

import os as _os
_os._exit(0)
