"""hammer.dll 20261112 in unicorn with tier0_20261112's math imports run natively (ctypes; the CRT's own code paths,
as on a real run). Any other import stops the run with its name. Shared by the light harnesses in this folder."""
import ctypes, os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "rnquery"))
import rn_emu  # noqa: E402
from unicorn.x86_const import UC_X86_REG_XMM0, UC_X86_REG_XMM1, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_RSP, \
    UC_X86_REG_RIP  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402

STUBS = 0x7ff0_0000
fbits, bitsf, f32 = rn_emu.fbits, rn_emu.bitsf, rn_emu.f32


class HammerEmu(rn_emu.Emu):
    """`extra`: import name -> handler(uc) for further imports; `data`: data import name -> the address its IAT slot
    holds (a data import's slot points at the variable)."""
    def __init__(self, dll="hammer_20261112.dll", tier0="tier0_20261112.dll", extra=None, data=None):
        super().__init__(dll, rsqrt=rn_emu.amd_rsqrt(), dpps=True)
        u = self.u
        u.mem_map(STUBS, 0x10000)
        u.mem_write(STUBS, b"\xc3" * 0x10000)
        self.n_stub = 0
        t0 = ctypes.WinDLL(os.path.abspath(os.path.join(rn_emu.BIN, tier0)))
        atan2 = t0.V_atan2f
        atan2.restype, atan2.argtypes = ctypes.c_float, [ctypes.c_float, ctypes.c_float]
        powf = t0.V_powf
        powf.restype, powf.argtypes = ctypes.c_float, [ctypes.c_float, ctypes.c_float]
        sincos = t0.V_sincosf
        sincos.restype, sincos.argtypes = None, [ctypes.c_float, ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_float)]

        def two(fn):
            def h(uc):
                a = bitsf(uc.reg_read(UC_X86_REG_XMM0) & 0xffffffff)
                b = bitsf(uc.reg_read(UC_X86_REG_XMM1) & 0xffffffff)
                uc.reg_write(UC_X86_REG_XMM0, fbits(fn(a, b)))
                self._ret(uc)
            return h

        def h_sincos(uc):
            a = bitsf(uc.reg_read(UC_X86_REG_XMM0) & 0xffffffff)
            s, c = ctypes.c_float(), ctypes.c_float()
            sincos(a, ctypes.byref(s), ctypes.byref(c))
            uc.mem_write(uc.reg_read(UC_X86_REG_RDX), struct.pack("<f", s.value))
            uc.mem_write(uc.reg_read(UC_X86_REG_R8), struct.pack("<f", c.value))
            self._ret(uc)

        def native1(fn):
            fn.restype, fn.argtypes = ctypes.c_float, [ctypes.c_float]

            def h(uc):
                uc.reg_write(UC_X86_REG_XMM0, fbits(fn(bitsf(uc.reg_read(UC_X86_REG_XMM0) & 0xffffffff))))
                self._ret(uc)
            return h

        crt = ctypes.CDLL("ucrtbase.dll")
        hooks = {b"V_atan2f": two(atan2), b"V_powf": two(powf), b"V_sincosf": h_sincos, b"V_tanf": native1(t0.V_tanf),
                 b"V_sinf": native1(t0.V_sinf), b"V_cosf": native1(t0.V_cosf), b"V_acosf": native1(t0.V_acosf), b"ceilf": native1(crt.ceilf),
                 b"floorf": native1(crt.floorf)}
        hooks.update(extra or {})
        data = data or {}
        self.pe.parse_data_directories()
        for e in self.pe.DIRECTORY_ENTRY_IMPORT:
            for i in e.imports:
                name = i.name or b"?"
                if name in data:
                    u.mem_write(i.address, struct.pack("<Q", data[name]))
                    continue
                fn = hooks.get(name) or self._unhandled((e.dll + b"!" + name).decode())
                u.mem_write(i.address, struct.pack("<Q", self._stub(fn)))
        self.img = bytes(u.mem_read(self.base, len(self.img)))
        self.heap_keep = self.brk

    def fresh(self):
        self.reset()
        self.brk = self.heap_keep

    def _stub(self, fn):
        a = STUBS + self.n_stub * 16
        self.n_stub += 1
        self.u.hook_add(UC_HOOK_CODE, lambda uc, addr, size, data: fn(uc), begin=a, end=a)
        return a

    def _unhandled(self, name):
        def f(uc):
            raise RuntimeError("unhandled import " + name)
        return f

    def _ret(self, uc):
        sp = uc.reg_read(UC_X86_REG_RSP)
        uc.reg_write(UC_X86_REG_RIP, struct.unpack("<Q", uc.mem_read(sp, 8))[0])
        uc.reg_write(UC_X86_REG_RSP, sp + 8)
