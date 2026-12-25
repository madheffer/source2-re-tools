"""hammer.dll 20261112 in unicorn with what its containers need: the UtlVector memory calls, g_pMemAlloc and the thread's
TLS block. subdiv_emu.py and overlay_emu.py run on it; `fresh()` starts a case, `skip(*addresses)` makes functions
return at once."""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lights"))
from hammer_emu import HammerEmu  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import UC_X86_REG_GS_BASE, UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9  # noqa: E402

e = HammerEmu()
u = e.u


def imp(slot_addr, fn):
    def h(uc):
        uc.reg_write(UC_X86_REG_RAX, fn(uc) or 0)
        e._ret(uc)
    u.mem_write(slot_addr, struct.pack("<Q", e._stub(h)))


# CalcNewAllocationCount: the count asked for, rounded up to a power of two
imp(0x18169d8e8, lambda uc: 1 << max(4, (uc.reg_read(UC_X86_REG_R8) - 1).bit_length()))
imp(0x18169d908, lambda uc: 0)  # CMemAllocSystemInitialize


def grown(ptr, size, old):
    a = e.malloc(size)
    if ptr and old:
        u.mem_write(a, bytes(u.mem_read(ptr, min(size, old))))
    return a


sizes = {}


def g_alloc(uc, ptr, size):
    a = grown(ptr, size, sizes.get(ptr, 0))
    sizes[a] = size
    return a


def method(fn):
    def h(uc):
        uc.reg_write(UC_X86_REG_RAX, fn(uc) or 0)
        e._ret(uc)
    return e._stub(h)


R = lambda uc, r: uc.reg_read(r)
# UtlVectorMemory_Alloc(ptr, realloc, new size, old size)
imp(0x18169d8f0, lambda uc: grown(R(uc, UC_X86_REG_RCX), R(uc, UC_X86_REG_R8), R(uc, UC_X86_REG_R9)))
# g_pMemAlloc: Alloc +8, Realloc +0x10, Free +0x18, GetSize +0x88; any other slot stops the run
VT = [e._stub(e._unhandled("g_pMemAlloc slot 0x%x" % (8 * k))) for k in range(24)]
VT[1] = method(lambda uc: g_alloc(uc, 0, R(uc, UC_X86_REG_RDX)))
VT[2] = method(lambda uc: g_alloc(uc, R(uc, UC_X86_REG_RDX), R(uc, UC_X86_REG_R8)))
VT[3] = method(lambda uc: 0)
VT[17] = method(lambda uc: sizes.get(R(uc, UC_X86_REG_RDX), 0))
e.img = e.read(e.base, len(e.img))


def skip(*addresses):
    for a in addresses:
        u.hook_add(UC_HOOK_CODE, lambda uc, addr, s, d: e._ret(uc), begin=a, end=a)


def fresh():
    e.fresh()
    # the TEB's TLS array (gs:[0x58]), slot 0 a zeroed block: the thread-safe statics' epoch
    u.reg_write(UC_X86_REG_GS_BASE, e.put(bytes(0x58) + struct.pack("<Q", e.put(struct.pack("<Q", e.put(bytes(0x1000)))))))
    sizes.clear()
    vt = e.put(struct.pack("<24Q", *VT))
    u.mem_write(0x18169d938, struct.pack("<Q", e.put(struct.pack("<Q", e.put(struct.pack("<Q", vt))))))
