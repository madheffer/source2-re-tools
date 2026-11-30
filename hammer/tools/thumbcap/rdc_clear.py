import os
import renderdoc as rd
log = open(os.path.join(os.environ["RDC_OUT"], "clears.txt"), "w")
try:
    cap = rd.OpenCaptureFile(); cap.OpenFile(os.environ["RDC_IN"], "", None)
    res, c = cap.OpenCapture(rd.ReplayOptions(), None)
    sd = c.GetStructuredFile()
    def walk(actions):
        for a in actions:
            if a.flags & rd.ActionFlags.Clear:
                chunk = sd.chunks[a.events[-1].chunkIndex]
                args = {chunk.GetChild(i).name: chunk.GetChild(i) for i in range(chunk.NumChildren())}
                col = args.get('ColorRGBA')
                vals = [col.GetChild(i).AsFloat() for i in range(col.NumChildren())] if col else None
                log.write("%d %s %s\n" % (a.eventId, a.GetName(sd), vals))
            walk(a.children)
    walk(c.GetRootActions())
except Exception:
    import traceback; log.write(traceback.format_exc())
log.close()
