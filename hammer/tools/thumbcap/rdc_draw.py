# dump, for given events: shaders' cbuffers, SRVs (names, sizes, formats), viewport, vertex inputs and the mesh's vertex data
import os, struct
import renderdoc as rd
src = os.environ["RDC_IN"]; out = os.environ["RDC_OUT"]; events = [int(x) for x in os.environ["RDC_EVENTS"].split(",")]
os.makedirs(out, exist_ok=True)
log = open(os.path.join(out, "draw.txt"), "w")
try:
    cap = rd.OpenCaptureFile(); cap.OpenFile(src, "", None)
    res, c = cap.OpenCapture(rd.ReplayOptions(), None)
    names = {r.resourceId: r.name for r in c.GetResources()}
    texs = {t.resourceId: t for t in c.GetTextures()}
    for ev in events:
        c.SetFrameEvent(ev, True); st = c.GetPipelineState()
        a = c.GetAction(ev) if hasattr(c, "GetAction") else None
        log.write("=== event %d\n" % ev)
        for stage, sn in ((rd.ShaderStage.Vertex, "vs"), (rd.ShaderStage.Pixel, "ps")):
            refl = st.GetShaderReflection(stage)
            if refl is None: continue
            log.write(" %s inputs %s\n" % (sn, [(s.semanticName, s.semanticIndex, s.varName) for s in refl.inputSignature]))
            for i, cb in enumerate(refl.constantBlocks):
                b = st.GetConstantBlock(stage, i, 0); d = b.descriptor
                data = c.GetBufferData(d.resource, d.byteOffset, d.byteSize if d.byteSize else cb.byteSize) if d.resource != rd.ResourceId.Null() else b""
                fn = "ev%d_%s_cb%d.bin" % (ev, sn, i); open(os.path.join(out, fn), "wb").write(data)
                log.write("  cb%d %s size %d vars %s\n" % (i, cb.name, len(data), [(v.name, v.byteOffset) for v in cb.variables][:60]))
            for u in st.GetReadOnlyResources(stage):
                rid = u.descriptor.resource
                if rid == rd.ResourceId.Null(): continue
                t = texs.get(rid)
                log.write("  srv %s %s %s %s\n" % (u.access.index, names.get(rid, rid), ("%dx%d x%d mips %d" % (t.width, t.height, t.arraysize, t.mips)) if t else "", u.descriptor.format.Name()))
        for o in st.GetOutputTargets():
            if o.resource != rd.ResourceId.Null(): log.write("  rtv %s %s\n" % (names.get(o.resource), o.format.Name()))
        vs = st.GetViewport(0) if hasattr(st, "GetViewport") else None
        if vs: log.write("  viewport %s\n" % [vs.x, vs.y, vs.width, vs.height])
        mesh = c.GetPostVSData(0, 0, rd.MeshDataStage.VSIn) if False else None
        for i, vb in enumerate(st.GetVBuffers()):
            if vb.resourceId == rd.ResourceId.Null(): continue
            data = c.GetBufferData(vb.resourceId, vb.byteOffset, min(vb.byteSize or 4096, 8192))
            open(os.path.join(out, "ev%d_vb%d.bin" % (ev, i)), "wb").write(data)
            log.write("  vb%d stride %d bytes %d\n" % (i, vb.byteStride, len(data)))
        for at in st.GetVertexInputs():
            log.write("  attr %s fmt %s vb %d off %d\n" % (at.name, at.format.Name(), at.vertexBuffer, at.byteOffset))
        ib = st.GetIBuffer()
        log.write("  ib %s\n" % (names.get(ib.resourceId),))
    log.flush()
except Exception:
    import traceback; log.write(traceback.format_exc())
log.close()

import os as _os
_os._exit(0)
