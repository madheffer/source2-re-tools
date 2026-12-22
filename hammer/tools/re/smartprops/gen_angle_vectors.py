"""gen_angle_vectors.py -- bit-exact vectors for AngleQuaternion 0x180076df0 of smartprops.dll 20261124 (QAngle* in rcx,
the quaternion in xmm0; three tier0 V_sincosf calls), run under unicorn with the real tier0 (sp_world.World: libm
answers from the repo's FMA-path ports, as in the e2e runs).

python gen_angle_vectors.py <out.json>
"""
import json
import random
import struct
import sys

from sp_world import World
from unicorn.x86_const import UC_X86_REG_XMM0

rnd = random.Random(20261124)


def f32bits(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


def main(out):
    w = World()
    special = [0.0, 90.0, -90.0, 180.0, -180.0, 360.0, 45.0, 1e-7, -1e-30, 12345.678, -98765.4, 1e6]
    angles = [[a, b, c] for a in special[:6] for b in special[:4] for c in special[:2]]
    angles += [[rnd.choice(special), rnd.choice(special), rnd.choice(special)] for _ in range(40)]
    angles += [[rnd.uniform(-720, 720) for _ in range(3)] for _ in range(400)]
    angles += [[rnd.uniform(-1e5, 1e5) for _ in range(3)] for _ in range(60)]
    res = []
    for a in angles:
        bits = [f32bits(x) for x in a]
        p = w.alloc(16, struct.pack("<3I", *bits))
        w.call(0x180076df0, p)
        if w.error:
            raise RuntimeError(w.error)
        q = w.u.reg_read(UC_X86_REG_XMM0).to_bytes(16, "little")
        res.append({"a": bits, "q": list(struct.unpack("<4I", q))})
    json.dump({"angleQuaternion": res}, open(out, "w"))
    print(out, len(res))


if __name__ == "__main__":
    main(sys.argv[1])
