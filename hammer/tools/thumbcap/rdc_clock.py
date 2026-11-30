import os, struct
import renderdoc as rd
out = open(os.environ["RDC_OUT"], "w")
try:
    cap = rd.OpenCaptureFile(); cap.OpenFile(os.environ["RDC_IN"], "", None)
    res, c = cap.OpenCapture(rd.ReplayOptions(), None)
    found = None
    def walk(acts):
        global found
        for a in acts:
            if found: return
            if a.flags & rd.ActionFlags.Drawcall:
                c.SetFrameEvent(a.eventId, True)
                st = c.GetPipelineState()
                for stage in (rd.ShaderStage.Vertex, rd.ShaderStage.Pixel):
                    refl = st.GetShaderReflection(stage)
                    if refl is None: continue
                    for i, cb in enumerate(refl.constantBlocks):
                        if cb.name == "PerViewConstantBuffer_t":
                            b = st.GetConstantBlock(stage, i, 0).descriptor
                            data = c.GetBufferData(b.resource, b.byteOffset, 640)
                            if len(data) >= 304:
                                found = (a.eventId, struct.unpack_from("<2f", data, 296)); return
            walk(a.children)
    walk(c.GetRootActions())
    out.write("%s\n" % (found,))
except Exception:
    import traceback; out.write(traceback.format_exc())
out.close()
os._exit(0)
