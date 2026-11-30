import os
import renderdoc as rd
out = open(os.environ["RDC_OUT"], "w")
try:
    cap = rd.OpenCaptureFile(); cap.OpenFile(os.environ["RDC_IN"], "", None)
    res, c = cap.OpenCapture(rd.ReplayOptions(), None)
    names = {r.resourceId: r.name for r in c.GetResources()}
    texs = {t.resourceId: t for t in c.GetTextures()}
    for ev in [int(x) for x in os.environ["RDC_EVENTS"].split(",")]:
        c.SetFrameEvent(ev, True)
        d = c.GetD3D11PipelineState()
        om = d.outputMerger
        bs = om.blendState
        out.write("ev %d a2c %s indep %s sampleMask %x\n" % (ev, bs.alphaToCoverage, bs.independentBlend, bs.sampleMask))
        for i, b in enumerate(bs.blends[:3]):
            out.write("  blend%d en %s mask %x color %s %s %s alpha %s %s %s\n" % (i, b.enabled, b.writeMask, b.colorBlend.source, b.colorBlend.destination, b.colorBlend.operation, b.alphaBlend.source, b.alphaBlend.destination, b.alphaBlend.operation))
        ds = om.depthStencilState
        out.write("  depth test %s write %s func %s\n" % (ds.depthEnable, ds.depthWrites, ds.depthFunction))
        dt = om.depthTarget.resource
        t = texs.get(dt)
        out.write("  depth target %s %s samples %s\n" % (names.get(dt), t.format.Name() if t else '', t.msSamp if t else ''))
        rs = d.rasterizer.state
        out.write("  raster cull %s msaa %s forcedSamples %s\n" % (rs.cullMode, rs.multisampleEnable, rs.forcedSampleCount))
except Exception:
    import traceback; out.write(traceback.format_exc())
out.close()

import os as _os
_os._exit(0)
