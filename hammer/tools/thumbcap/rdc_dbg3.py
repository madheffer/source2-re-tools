import os
import renderdoc as rd
out = os.environ["RDC_OUT"]
log = open(os.path.join(out, os.environ.get('RDC_NAME', 'dbg.txt')), "w")
try:
    cap = rd.OpenCaptureFile(); cap.OpenFile(os.environ["RDC_IN"], "", None)
    res, c = cap.OpenCapture(rd.ReplayOptions(), None)
    c.SetFrameEvent(int(os.environ.get('RDC_EV', '508')), True)
    inp = rd.DebugPixelInputs()
    trace = c.DebugPixel(int(os.environ.get('RDC_X', '64')), int(os.environ.get('RDC_Y', '64')), inp)
    if trace.debugger is None:
        log.write("no debugger\n")
    else:
        refl = c.GetPipelineState().GetShaderReflection(rd.ShaderStage.Pixel)
        dis = c.DisassembleShader(c.GetPipelineState().GetGraphicsPipelineObject(), refl, "")
        open(os.path.join(out, os.environ.get('RDC_NAME', 'dbg.txt') + '.dxbc'), "w").write(dis)
        step = 0
        while True:
            states = c.ContinueDebug(trace.debugger)
            if len(states) == 0: break
            for s in states:
                for ch in s.changes:
                    v = ch.after
                    vals = [v.value.f32v[i] for i in range(v.columns)] if v.type in (rd.VarType.Float, rd.VarType.Unknown) else [v.value.u32v[i] for i in range(v.columns)]
                    log.write("%d %d %s %s %s\n" % (step, s.nextInstruction, v.name, str(v.type), [round(x, 6) if isinstance(x, float) else x for x in vals]))
                step += 1

except Exception:
    import traceback; log.write(traceback.format_exc())
log.close()

import os as _os
_os._exit(0)
