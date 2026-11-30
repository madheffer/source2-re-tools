# list every draw/dispatch/clear: event, name, index count, outputs (name fmt WxH), and the VS/PS shader ids
import os
import renderdoc as rd
src = os.environ["RDC_IN"]; out = os.environ["RDC_OUT"]
log = open(out, "w")
try:
    cap = rd.OpenCaptureFile(); cap.OpenFile(src, "", None)
    res, c = cap.OpenCapture(rd.ReplayOptions(), None)
    sd = c.GetStructuredFile(); names = {r.resourceId: r.name for r in c.GetResources()}; texs = {t.resourceId: t for t in c.GetTextures()}
    def walk(acts):
        for a in acts:
            if a.flags & (rd.ActionFlags.Drawcall | rd.ActionFlags.Dispatch | rd.ActionFlags.Clear | rd.ActionFlags.Copy):
                outs = ["%s %s %dx%d" % (names.get(o, o), texs[o].format.Name(), texs[o].width, texs[o].height) for o in a.outputs if o != rd.ResourceId.Null() and o in texs]
                c.SetFrameEvent(a.eventId, False); st = c.GetPipelineState()
                vs = st.GetShader(rd.ShaderStage.Vertex); ps = st.GetShader(rd.ShaderStage.Pixel)
                srvs = [names.get(u.descriptor.resource, '') for u in st.GetReadOnlyResources(rd.ShaderStage.Pixel) if u.descriptor.resource != rd.ResourceId.Null()][:6]
                log.write("%d %s idx %d inst %d vs %s ps %s -> %s srv %s\n" % (a.eventId, a.GetName(sd)[:40], a.numIndices, a.numInstances, vs, ps, outs, srvs))
            walk(a.children)
    walk(c.GetRootActions())
except Exception:
    import traceback; log.write(traceback.format_exc())
log.close()

import os as _os
_os._exit(0)
