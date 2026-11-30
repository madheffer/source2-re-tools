import os
import renderdoc as rd
src = os.environ["RDC_IN"]; outdir = os.environ["RDC_OUT"]; ev = int(os.environ["RDC_EVENTS"])
log = open(os.path.join(outdir, "bufs.txt"), "w")
try:
    cap = rd.OpenCaptureFile(); cap.OpenFile(src, "", None)
    res, c = cap.OpenCapture(rd.ReplayOptions(), None)
    names = {r.resourceId: r.name for r in c.GetResources()}
    bufs = {b.resourceId: b for b in c.GetBuffers()}
    c.SetFrameEvent(ev, True); st = c.GetPipelineState()
    for stage in (rd.ShaderStage.Vertex, rd.ShaderStage.Pixel):
        for u in st.GetReadOnlyResources(stage):
            rid = u.descriptor.resource
            if rid in bufs:
                b = bufs[rid]
                data = c.GetBufferData(rid, 0, b.length)
                fn = "ev%d_%s_buf_%s.bin" % (ev, str(stage).split('.')[-1], str(rid).split('::')[-1])
                open(os.path.join(outdir, fn), "wb").write(data)
                log.write("%s idx %s %s len %d -> %s\n" % (stage, u.access.index, names.get(rid, rid), b.length, fn))
    refl = st.GetShaderReflection(rd.ShaderStage.Pixel)
    for r in refl.readOnlyResources: log.write("ps ro %s bind %d\n" % (r.name, r.fixedBindNumber))
except Exception:
    import traceback; log.write(traceback.format_exc())
log.close()
