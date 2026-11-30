import os
import renderdoc as rd
out = os.environ["RDC_OUT"]
log = open(os.path.join(out, "hdr.txt"), "w")
try:
    cap = rd.OpenCaptureFile(); cap.OpenFile(os.environ["RDC_IN"], "", None)
    res, c = cap.OpenCapture(rd.ReplayOptions(), None)
    names = {r.resourceId: r.name for r in c.GetResources()}
    for ev, tag in ((508, "hdr"), (1073, "ldr")):
        c.SetFrameEvent(ev, True)
        st = c.GetPipelineState()
        for o in st.GetOutputTargets():
            if o.resource == rd.ResourceId.Null(): continue
            data = c.GetTextureData(o.resource, rd.Subresource(0, 0, 0))
            open(os.path.join(out, tag + ".raw"), "wb").write(data)
            log.write("%d %s %s %d\n" % (ev, tag, names.get(o.resource), len(data)))
    vp = None
    c.SetFrameEvent(508, True); st = c.GetPipelineState()
    log.write("viewport %s\n" % str([(v.x, v.y, v.width, v.height) for v in st.GetViewports()][:1]))
except Exception:
    import traceback; log.write(traceback.format_exc())
log.close()
