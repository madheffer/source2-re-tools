# qrenderdoc --python: dump constant buffers, SRVs, RTV formats and pixels at given events of a D3D11 capture.
import os, json
import renderdoc as rd
src = os.environ["RDC_IN"]; outdir = os.environ["RDC_OUT"]; events = [int(x) for x in os.environ["RDC_EVENTS"].split(",")]
os.makedirs(outdir, exist_ok=True)
log = open(os.path.join(outdir, "dump.txt"), "w")
try:
    cap = rd.OpenCaptureFile(); assert cap.OpenFile(src, "", None) == rd.ResultCode.Succeeded
    res, c = cap.OpenCapture(rd.ReplayOptions(), None); assert res == rd.ResultCode.Succeeded
    names = {r.resourceId: r.name for r in c.GetResources()}
    texs = {t.resourceId: t for t in c.GetTextures()}
    for ev in events:
        c.SetFrameEvent(ev, True)
        st = c.GetPipelineState()
        log.write("=== event %d\n" % ev)
        for stage, sn in ((rd.ShaderStage.Vertex, "vs"), (rd.ShaderStage.Pixel, "ps"), (rd.ShaderStage.Compute, "cs")):
            refl = st.GetShaderReflection(stage)
            if refl is None: continue
            log.write(" %s shader %s entry %s\n" % (sn, st.GetShader(stage), st.GetShaderEntryPoint(stage)))
            for i, cb in enumerate(refl.constantBlocks):
                b = st.GetConstantBlock(stage, i, 0)
                d = b.descriptor
                size = d.byteSize if d.byteSize else cb.byteSize
                data = c.GetBufferData(d.resource, d.byteOffset, size) if d.resource != rd.ResourceId.Null() else b""
                fn = "ev%d_%s_cb%d_%s.bin" % (ev, sn, i, cb.name.replace("/", "_"))
                open(os.path.join(outdir, fn), "wb").write(data)
                log.write("  cb%d %s bind %d size %d -> %s (%s)\n" % (i, cb.name, cb.fixedBindNumber, len(data), fn, names.get(d.resource, d.resource)))
            for i, ro in enumerate(refl.readOnlyResources):
                try:
                    used = st.GetReadOnlyResources(stage)
                except Exception:
                    used = []
                break
            for u in st.GetReadOnlyResources(stage):
                rid = u.descriptor.resource
                if rid == rd.ResourceId.Null(): continue
                t = texs.get(rid)
                log.write("  srv %s %s %s fmt %s\n" % (u.access.index if hasattr(u, 'access') else '?', names.get(rid, rid), ("%dx%d x%d" % (t.width, t.height, t.arraysize)) if t else "", u.descriptor.format.Name()))
        for o in st.GetOutputTargets():
            if o.resource == rd.ResourceId.Null(): continue
            log.write("  rtv %s view fmt %s\n" % (names.get(o.resource, o.resource), o.format.Name()))
            t = texs.get(o.resource)
            for (x, y) in ((128, 128), (5, 5), (250, 250), (128, 5)):
                v = c.PickPixel(o.resource, rd.Subresource(0, 0, 0), x, y, rd.CompType.Typeless) if False else c.PickPixel(o.resource, x, y, rd.Subresource(0, 0, 0), rd.CompType.Float)
                log.write("    px(%d,%d) = %s\n" % (x, y, list(v.floatValue)))
        log.flush()
except Exception as e:
    import traceback; log.write("ERROR " + traceback.format_exc())
log.close()
