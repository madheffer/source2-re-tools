"""The inverse bind pose of random skeletons by meshsystem_20261124.dll's own code: 0x180030840 (a bone on its parent) and
0x180030990 (turned round) as 0x180038f90 and 0x18003a190 call them, run natively (they only compute; Windows only). The constants its
start-up writes (the root's start 0x180182d80 and the quaternion 0x180207a60) are the identity. For skinned-snapshot-dll.test.ts.

    python inverse_bind_run.py <out.json> [skeletons] [seed]   (HAMMER_BINARIES = the folder of the dll)"""
import ctypes, json, os, random, struct, sys

k = ctypes.WinDLL("kernel32"); k.LoadLibraryExW.restype = ctypes.c_void_p; k.LoadLibraryExW.argtypes = [ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_uint32]
k.VirtualAlloc.restype = ctypes.c_void_p; k.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_uint32]
k.VirtualProtect.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_void_p]
base = k.LoadLibraryExW(os.path.abspath(os.path.join(os.environ["HAMMER_BINARIES"], "meshsystem_20261124.dll")), None, 1)  # DONT_RESOLVE_DLL_REFERENCES
at = base + 0x207a60; k.VirtualProtect(at, 16, 0x40, ctypes.byref(ctypes.c_uint32())); ctypes.memmove(at, struct.pack("<4f", 0, 0, 0, 1), 16)
code = k.VirtualAlloc(None, 4096, 0x3000, 0x40)


def thunk(at, load, fn):
    """Loads xmm0..3 (or rcx) from [rcx], calls, and stores xmm0 and xmm1 at [rdx]."""
    body = b"\x53\x48\x89\xd3\x48\x83\xec\x20" + load + b"\x48\xb8" + struct.pack("<Q", fn) + b"\xff\xd0" + b"\x0f\x11\x03\x0f\x11\x4b\x10" + b"\x48\x83\xc4\x20\x5b\xc3"
    ctypes.memmove(code + at, body, len(body)); return ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p)(code + at)


on = thunk(0, b"\x0f\x10\x01\x0f\x10\x49\x10\x0f\x10\x51\x20\x0f\x10\x59\x30", base + 0x30840); turned = thunk(256, b"", base + 0x30990)
def run(fn, *v): i, o = ctypes.create_string_buffer(struct.pack("<%df" % len(v), *v)), ctypes.create_string_buffer(32); fn(ctypes.addressof(i), ctypes.addressof(o)); return o.raw


random.seed(int(sys.argv[3]) if len(sys.argv) > 3 else 1); R, F = random, lambda x: struct.unpack("<f", struct.pack("<f", x))[0]
def local():
    q = [R.gauss(0, 1) for _ in range(4)]; n = sum(x * x for x in q) ** 0.5 / R.choice([1, 1, 1, 0.98]); q = [F(x / n) for x in q]
    if R.random() < 0.1: q = [0.0, 0.0, 0.0, 1.0]
    if R.random() < 0.02: q = [0.0] * 4
    return [*(F(R.uniform(-40, 40)) for _ in range(3)), R.choice([1.0, 1.0, 1.0, F(R.uniform(0.3, 2)), 0.0 if R.random() < 0.1 else 1.0]), *q]


out = []
for _ in range(int(sys.argv[2]) if len(sys.argv) > 2 else 20):
    bones, world, res = [], [], []
    for i in range(R.randint(1, 12)):
        p, v = R.randint(-1, i - 1), local(); bones.append(dict(parent=p, v=v))
        up = struct.unpack("<8f", world[p]) if p >= 0 else (0, 0, 0, 1, 0, 0, 0, 1)
        world.append(run(on, *up, *v)); res.append(struct.unpack("<8I", run(turned, *struct.unpack("<8f", world[i]))))
    out.append(dict(bones=bones, out=res))
json.dump(out, open(sys.argv[1], "w"), separators=(",", ":")); print(len(out), "skeletons")
