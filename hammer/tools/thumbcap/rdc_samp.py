import os
import renderdoc as rd
out = open(os.environ["RDC_OUT"], "w")
try:
    cap = rd.OpenCaptureFile(); cap.OpenFile(os.environ["RDC_IN"], "", None)
    res, c = cap.OpenCapture(rd.ReplayOptions(), None)
    for ev in [int(x) for x in os.environ["RDC_EVENTS"].split(",")]:
        c.SetFrameEvent(ev, True)
        st = c.GetPipelineState()
        out.write("ev %d\n" % ev)
        for u in st.GetSamplers(rd.ShaderStage.Pixel):
            s = u.sampler
            keys = [k for k in dir(s) if not k.startswith("_") and not callable(getattr(s, k))]
            out.write("  s%s %s\n" % (u.access.index, " ".join("%s=%s" % (k, getattr(s, k)) for k in keys)))
except Exception:
    import traceback; out.write(traceback.format_exc())
out.close()
os._exit(0)
