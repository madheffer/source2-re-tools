import os
import renderdoc as rd
out = os.environ["RDC_OUT"]
try:
    cap = rd.OpenCaptureFile(); cap.OpenFile(os.environ["RDC_IN"], "", None)
    res, c = cap.OpenCapture(rd.ReplayOptions(), None)
    c.SetFrameEvent(int(os.environ["RDC_EV"]), True)
    st = c.GetPipelineState()
    vb = st.GetVBuffers()[0]
    data = c.GetBufferData(vb.resourceId, vb.byteOffset, 441 * vb.byteStride)
    open(out, "wb").write(data)
except Exception:
    import traceback; open(out + ".err", "w").write(traceback.format_exc())

import os as _os
_os._exit(0)
