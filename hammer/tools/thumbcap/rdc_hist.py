import os
import renderdoc as rd
out = open(os.environ["RDC_OUT"], "w")
try:
    cap = rd.OpenCaptureFile(); cap.OpenFile(os.environ["RDC_IN"], "", None)
    res, c = cap.OpenCapture(rd.ReplayOptions(), None)
    names = {r.resourceId: r.name for r in c.GetResources()}
    tex = [t for t in c.GetTextures() if names.get(t.resourceId, '') == os.environ["RDC_TEX"]][0]
    c.SetFrameEvent(int(os.environ["RDC_EV"]), True)
    for (x, y) in [tuple(map(int, p.split(','))) for p in os.environ["RDC_PX"].split(' ')]:
        h = c.PixelHistory(tex.resourceId, x, y, rd.Subresource(0, 0, 0), rd.CompType.Typeless)
        for m in h:
            out.write("%d,%d ev %d prim %d pre %s shader %s post %s depth %s/%s flags %s\n" % (x, y, m.eventId, m.primitiveID,
                list(m.preMod.col.floatValue), list(m.shaderOut.col.floatValue), list(m.postMod.col.floatValue), m.preMod.depth, m.postMod.depth,
                [n for n in ('sampleMasked','backfaceCulled','depthClipped','viewClipped','scissorClipped','shaderDiscarded','depthTestFailed','stencilTestFailed','unboundPS','predicationSkipped') if getattr(m, n)]))
except Exception:
    import traceback; out.write(traceback.format_exc())
out.close()
