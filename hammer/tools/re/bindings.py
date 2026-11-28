r"""bindings.py <dll> --out <json> [--debug] -- Hammer's command bindings: bind-target descriptors and handlers.

Produced for docs/data/bindings.json by running, from tools/re:
    python bindings.py binaries\hammer_20261112.dll --out ../../docs/data/bindings.json

Every IBindTarget class (CHammerApp, CHammerEditorSession, CToolClipper, ...) has a
CBindTargetDescriptor<T> (a static global, or a member built by a constructor: CBindableCamera,
CQToolSceneWidget, CQSessionCycleWidget):

  descriptor   +0 vtbl, +8 hash(context), +0x10 "<Context>", +0x18 "<Class>", +0x20 "<file.cpp>",
               +0x28 line, +0x40 count, +0x48 CBindableCommand* entries (CUtlVector)
  entry        alloc(0x240), CBaseBindableCommand ctor, then the CBindableCommand<T> vtbl:
               +8 name, +0x10 HASH_FN(name) = MurmurHash2(lower(name), len, 0x31415926),
               +0x20 required target bind flags (0 = any; (IBindTarget vf4 & req) == req),
               +0x24 modifier index (-1 = ordinary command),
               +0x28 capture flags (bit0 mouse capture, bit1 hide cursor, bit2/bit3 capture mode 1/2),
               +0x2c flags (bit0/bit1 set on some commands; consumer not established),
               +0x30 small-drag-threshold flag (3 px instead of 5), +0x38 optional enable predicate,
               eight std::function phase slots (0x40 bytes, impl pointer at +0x38) at +0x40 .. +0x200:
               slot = 0x40 + 0x40*phase; CBindableCommand::Execute(target, phase) calls slot[phase]
               (phases: docs/re/APP.md, "Input binding manager").

An entry is looked up by name hash first and created only when absent, so one command is often
"registered" several times (once per callback, or again just to set flags); every lookup of the
same name inside one descriptor is merged into one command record here.

Registration forms decoded (linear runs inside the descriptor initializer; registers, stack slots,
the frame pointer and xmm copies are tracked so a callback lands on the entry it is stored into):
  entry lookup
  A  inline: HASH_FN(name) (or HashString 0x18009d730, or an inlined hash) -> search the entry vector
     -> alloc 0x240 -> name stored at [E+8]; the allocation's register is the entry
  B  FindOrAdd(desc, "Name"): a small per-descriptor helper (calls HASH_FN, allocates 0x240) that
     returns E in rax; some helpers have the name built in (CPointOnLineManipulator "Drag")
  callback into E + slot
  S  std::function swap: tmp = {_Func_impl vtbl, PMF[, bound args]}; SWAP_FN(&tmp, E + slot)
  I  the same with the move-assignment inlined: the impl pointer is stored at E + slot + 0x38
  O  slot.operator=(&pmf) out of line (rcx = E + slot, rdx = &pmf; the callee swaps)
  K  phase-indexed setter Set(E, phase=edx, pmf | &pmf): the setter computes E + 0x40 + 0x40*edx
  F  fixed-slot setter Set(E, &pmf, bound args in r9 / on the stack) -> one slot (usually +0x180)
  setters/helpers are classified by reading the callee: `lea r, [rcx+slot]` (F) or
  `movsxd r, edx; ...; shl r, 6` (K), both taking the callback in r8; FindOrAdd as above.
  Bound arguments (std::bind(pmf, _1, v...)) are read from the setter's r9/stack arguments, or, for
  S/I, at the offsets the _Func_impl's _Do_call (vtbl[2]) reads (>= +0x18), e.g. NextSession 1 /
  PreviousSession 0 on one handler, ToolEntity -> SelectToolById(6).

Commands left without a callback are classified:
  modifier   modifier != -1: the bind manager starts them as active commands ("EXEC-BEGIN-MODIFIER",
             CQInputBindManager::FindMatchingBindings 0x1813106c0) and the target polls them with
             IBindTarget::IsModifierActive(targetId, modifier) 0x1813069d0 -> 0x18130fcc0
  polled     the hash appears as `mov edx, imm32` before IBindTarget::GetCommandValue(target, hash)
             0x181306480 -> CQInputBindManager 0x18130eb30, which returns the active command's analog
             value (state +0x44: 4 -> 0.25, 5 -> 0.5, 6/7 -> 1.0); polled_by lists the callers
  declared   neither: the entry only carries flags; invoking it runs no code

Output per command: command, callbacks [{slot, fn, setter?, args?}], entry_fn? (form B helper),
enable_fn?, polled_by?, and only when not the ctor default: required_flags, modifier,
capture_flags, flags_2c, small_drag.
"""
import argparse, bisect, collections, json, os, re, struct, sys
import capstone
from capstone.x86 import X86_OP_MEM, X86_OP_IMM, X86_OP_REG

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hdis import Module  # noqa: E402

SEED = 0x31415926
SEED_B = struct.pack("<I", SEED)
MURMUR_M = struct.pack("<I", 0x5bd1e995)    # MurmurHash2 multiplier (imul r, r, 0x5bd1e995)
ENTRY_SIZE = 0x240
SLOTS = set(range(0x40, 0x240, 0x40))
FIELDS = {0x20: ("required_flags", 0), 0x24: ("modifier", -1), 0x28: ("capture_flags", 0), 0x2c: ("flags_2c", 0),
          0x30: ("small_drag", 0)}    # entry offset -> (JSON field, CBaseBindableCommand ctor default)
VOLATILE = ("rax", "rcx", "rdx", "r8", "r9", "r10", "r11")

GPR = {}
for r in ("ax", "bx", "cx", "dx"):
    for n in ("r" + r, "e" + r, r, r[0] + "l", r[0] + "h"):
        GPR[n] = "r" + r
for r in ("si", "di", "bp", "sp"):
    for n in ("r" + r, "e" + r, r, r + "l"):
        GPR[n] = "r" + r
for k in range(8, 16):
    for s in ("", "d", "w", "b"):
        GPR[f"r{k}{s}"] = f"r{k}"
STACK = ("rsp", "rbp")


def murmur2(key, seed=SEED):
    """MurmurHash2 as HASH_FN computes it (HASH_FN lower-cases the name first: CBufferString::ToLowerFast)"""
    m, h, n = 0x5bd1e995, (seed ^ len(key)) & 0xffffffff, len(key)
    i = 0
    while n >= 4:
        k = struct.unpack_from("<I", key, i)[0]
        k = (k * m) & 0xffffffff; k ^= k >> 24; k = (k * m) & 0xffffffff
        h = ((h * m) & 0xffffffff) ^ k
        i += 4; n -= 4
    if n == 3:
        h ^= key[i + 2] << 16
    if n >= 2:
        h ^= key[i + 1] << 8
    if n >= 1:
        h ^= key[i]; h = (h * m) & 0xffffffff
    h ^= h >> 13; h = (h * m) & 0xffffffff; h ^= h >> 15
    return h


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dll"); ap.add_argument("--out", required=True)
    ap.add_argument("--hash", default="0x180098160"); ap.add_argument("--swap", default="0x1800ba840")
    ap.add_argument("--hashstr", default="0x18009d730", help="HashString(str, seed): strlen + tail-jump to HASH_FN")
    ap.add_argument("--poll", default="0x181306480,0x18130eb30",
                    help="IBindTarget::GetCommandValue(target, cmdHash) wrapper and the manager method it calls")
    ap.add_argument("--debug", action="store_true", help="print unattributed callbacks and odd stores")
    ap.add_argument("--commands", help="unused (the keybinding list is no longer needed); kept for old command lines")
    a = ap.parse_args()
    m = Module(a.dll)
    HASH, SWAP = int(a.hash, 16), int(a.swap, 16)
    HASHSTR = int(a.hashstr, 16)
    base, img = m.base, m.img
    text = [s for s in m.pe.sections if s.Characteristics & 0x20000000][0]
    lo = text.VirtualAddress
    data = img[lo:lo + text.Misc_VirtualSize]
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64); md.detail = True
    is_code = lambda va: lo <= va - base < lo + text.Misc_VirtualSize
    dbg = (lambda *x: print(*x, file=sys.stderr)) if a.debug else (lambda *x: None)

    def astr(va):
        """printable-ASCII C string at va (every command/header string is ASCII; code bytes and
        pointer tables can decode as UTF-16 'text', so no UTF-16 here)"""
        o = va - base
        if not (0 <= o < len(img)):
            return None
        e = img.find(b"\0", o, o + 400)
        b = img[o:e] if e > o else b""
        return b.decode() if len(b) >= 2 and all(32 <= c < 127 for c in b) else None

    def chunk(va):
        i = bisect.bisect_right(m.starts, va - base) - 1
        if i < 0:
            return None
        s = m.starts[i]
        return (base + s, base + m.ends[s]) if s <= va - base < m.ends[s] else None

    cg = lambda n: GPR.get(n, n)

    # ---- callee classification -------------------------------------------------------------
    kinds = {}

    def callee(t):
        """('find', built-in name | None) | ('setter', {slot | indexed, r9, stack_args}) | None"""
        if t in kinds:
            return kinds[t]
        k = None
        b = chunk(t)
        if b and b[0] == t and t in targets:     # only real call targets (never a continuation chunk)
            ins = list(md.disasm(img[t - base:b[1] - base], t))
            has_hash = any(i.mnemonic == "call" and i.operands and i.operands[0].type == X86_OP_IMM
                           and i.operands[0].imm == HASH for i in ins) or \
                MURMUR_M in img[t - base:b[1] - base]       # MurmurHash2 inlined (qcontrols descriptors)
            has_alloc = any(i.mnemonic == "mov" and i.op_str in ("edx, 0x240", "ecx, 0x240") for i in ins)
            if has_hash and has_alloc and b[1] - b[0] < 0x400:
                # FindOrAdd(desc, name in rdx), or a helper with the name built in (lea rcx, "Drag")
                rs, names = {}, set()
                for i in ins:
                    ops = i.operands
                    if i.mnemonic == "lea" and ops[1].type == X86_OP_MEM and ops[1].mem.base == capstone.x86.X86_REG_RIP:
                        rs[cg(i.reg_name(ops[0].reg))] = astr(i.address + i.size + ops[1].mem.disp)
                    elif i.mnemonic == "mov" and len(ops) == 2 and ops[0].type == X86_OP_REG and ops[1].type == X86_OP_REG:
                        rs[cg(i.reg_name(ops[0].reg))] = rs.get(cg(i.reg_name(ops[1].reg)))
                    elif i.mnemonic == "call" and ops[0].type == X86_OP_IMM and ops[0].imm == HASH:
                        names.add(rs.get("rcx"))
                # one name at most (a small descriptor constructor hashes several: not a finder)
                if len(names - {None}) <= 1:
                    k = ("find", next(iter(names - {None}), None))
            else:
                al, frame, slot, idx, shl = {"rcx"}, 0, None, None, False
                r9 = r8 = None       # None unknown, True read-before-write, False written first
                sargs = set()
                for i in ins[:80]:
                    if i.mnemonic == "call":
                        break
                    ops = i.operands
                    if i.mnemonic == "push":
                        frame += 8
                    elif i.mnemonic == "sub" and ops[0].type == X86_OP_REG and i.reg_name(ops[0].reg) == "rsp" \
                            and ops[1].type == X86_OP_IMM:
                        frame += ops[1].imm
                    rd, wr = i.regs_access()
                    if r9 is None:
                        if any(cg(i.reg_name(r)) == "r9" for r in rd):
                            r9 = True
                        elif any(cg(i.reg_name(r)) == "r9" for r in wr):
                            r9 = False
                    if r8 is None:
                        if any(cg(i.reg_name(r)) == "r8" for r in rd):
                            r8 = True
                        elif any(cg(i.reg_name(r)) == "r8" for r in wr):
                            r8 = False
                    for o in ops:
                        if o.type == X86_OP_MEM and o.mem.base and i.reg_name(o.mem.base) == "rsp" \
                                and o.mem.disp >= frame + 0x28 and o is ops[-1] and i.mnemonic != "lea":
                            sargs.add((o.mem.disp - frame - 0x28) // 8)
                    if i.mnemonic == "mov" and len(ops) == 2 and ops[0].type == X86_OP_REG and ops[1].type == X86_OP_REG \
                            and i.reg_name(ops[1].reg) in al:
                        al.add(i.reg_name(ops[0].reg))
                    if i.mnemonic == "lea" and ops[1].mem.base and i.reg_name(ops[1].mem.base) in al \
                            and ops[1].mem.index == 0 and ops[1].mem.disp in SLOTS and slot is None:
                        slot = ops[1].mem.disp
                    if i.mnemonic == "movsxd" and ops[1].type == X86_OP_REG and i.reg_name(ops[1].reg) == "edx":
                        idx = i.reg_name(ops[0].reg)
                    if i.mnemonic == "shl" and idx and ops[0].type == X86_OP_REG and i.reg_name(ops[0].reg) == idx \
                            and ops[1].type == X86_OP_IMM and ops[1].imm == 6:
                        shl = True
                info = {"r9": bool(r9), "stack_args": sorted(sargs)}
                if not r8:
                    pass             # a setter receives the callback in r8 (rules out e.g. the entry dtor)
                elif shl:
                    k = ("setter", dict(info, indexed=True))
                elif slot is not None:
                    k = ("setter", dict(info, slot=slot))
        kinds[t] = k
        return k

    assigners = {}

    def assigner(t):
        """std::function::operator=(pmf) out of line: reads the PMF at [rdx] and swaps into rcx"""
        if t not in assigners:
            b = chunk(t)
            ins = list(md.disasm(img[t - base:b[1] - base], t))[:40] if b and b[0] == t else []
            assigners[t] = any(i.mnemonic == "movups" and i.op_str.endswith("[rdx]") for i in ins) and \
                any(i.mnemonic == "call" and i.operands[0].type == X86_OP_IMM and i.operands[0].imm == SWAP for i in ins)
        return assigners[t]

    bounds = {}

    def bound(vt):
        """offsets of bound arguments inside a std::function impl, read off its _Do_call (vtbl[2]):
        `mov rax, rcx; movsxd rcx, [rcx+0x10] (this adjust); add rcx, [rdx]; movzx edx, [rax+0x18]...;
        jmp [rax+8] (the PMF)`; offsets >= 0x18 are the bound values, in argument order"""
        if vt not in bounds:
            offs = []
            o = vt + 0x10 - base
            dc = struct.unpack_from("<Q", img, o)[0] if 0 <= o < len(img) - 8 else 0
            if is_code(dc):
                impl = {"rcx"}
                for i in md.disasm(img[dc - base:dc - base + 0x40], dc):
                    ops = i.operands
                    if i.mnemonic == "mov" and len(ops) == 2 and ops[1].type == X86_OP_REG \
                            and i.reg_name(ops[1].reg) == "rcx" and ops[0].type == X86_OP_REG:
                        impl.add(i.reg_name(ops[0].reg))
                    if i.mnemonic in ("jmp", "ret", "call"):
                        break
                    for op in ops[1:]:
                        if op.type == X86_OP_MEM and op.mem.base and i.reg_name(op.mem.base) in impl \
                                and op.mem.disp >= 0x18 and i.mnemonic in ("mov", "movzx", "movsx", "movss", "movsd"):
                            offs.append(op.mem.disp)
            bounds[vt] = offs
        return bounds[vt]

    # ---- sites: HASH_FN calls with the bind seed, and calls to FindOrAdd helpers --------------
    sites = []
    calls = []
    for mm in re.finditer(rb"\xe8", data):
        q = mm.start()
        if q + 5 > len(data):
            continue
        t = base + lo + q + 5 + struct.unpack_from("<i", data, q + 1)[0]
        if not is_code(t):
            continue
        if t == HASH and b"\x41\xb8\x26\x59\x41\x31" in data[max(0, q - 48):q]:
            sites.append(base + lo + q)
        elif t == HASHSTR and b"\xba\x26\x59\x41\x31" in data[max(0, q - 48):q]:
            sites.append(base + lo + q)
        else:
            calls.append((base + lo + q, t))
    # descriptors whose hashing is inlined (CBufferString::ToLowerFast + MurmurHash2, no HASH_FN call):
    # chunks holding the MurmurHash2 multiplier, the bind seed and a 0x240 allocation size
    seen = set()
    for mm in re.finditer(re.escape(MURMUR_M), data):
        c = chunk(base + lo + mm.start())
        if c and c[0] not in seen:
            seen.add(c[0])
            body = img[c[0] - base:c[1] - base]
            if SEED_B in body and (b"\xb9\x40\x02\x00\x00" in body or b"\xba\x40\x02\x00\x00" in body):
                sites.append(base + lo + mm.start())
    sites.sort()
    hcallers = set()
    for s in sites:
        c = chunk(s)
        if c:
            hcallers.add(c[0])
    targets = {t for _, t in calls}
    finders = {f for f in hcallers if f in targets and (callee(f) or ("",))[0] == "find"}
    sites += [s for s, t in calls if t in finders]
    sites.sort()
    clusters = []
    for s in sites:
        if clusters and s - clusters[-1][1] < 0x3000:
            clusters[-1][1] = s
        else:
            clusters.append([s, s])

    def stream(c0, c1):
        """Instructions of every pdata chunk from the one holding c0 through the one holding c1, then one more."""
        i = bisect.bisect_right(m.starts, c0 - base) - 1
        for _ in range(4):   # back over chained (contiguous) chunks to the prologue
            if i > 0 and m.ends[m.starts[i - 1]] == m.starts[i]:
                i -= 1
        last = bisect.bisect_right(m.starts, c1 - base) - 1 + 1
        while i <= last and i < len(m.starts):
            s0 = base + m.starts[i]; e0 = base + m.ends[m.starts[i]]
            if s0 in finders or (s0 in targets and (callee(s0) or ("",))[0] == "setter"):
                # a FindOrAdd / setter body is not a registration run
                i += 1
                continue
            for ins in md.disasm(img[s0 - base:e0 - base], s0):
                yield ins
            i += 1

    descs = []

    def header(strs):
        """context/class/file from the string stores: a static descriptor gets them at G+0x10/+0x18/+0x20
        (consecutive globals), a constructed one at [this+0x10/+0x18/+0x20]"""
        at = {k: s for k, s, _ in strs}
        for k, s, _ in strs:
            if k[0] == "rip" and ("rip", k[1] + 8) in at:
                return [s, at[("rip", k[1] + 8)]] + ([at[("rip", k[1] + 0x10)]] if ("rip", k[1] + 0x10) in at else [])
            if k == ("reg", 0x10) and ("reg", 0x18) in at:
                return [s, at[("reg", 0x18)]] + ([at[("reg", 0x20)]] if ("reg", 0x20) in at else [])
        return None

    def add_str(key, s, at):
        """a string stored to a descriptor-header-like location; a file name stored after commands
        starts the next descriptor, taking the header strings stored since the last command"""
        nonlocal d, cur
        if d is not None and d["cmds"] and s.lower().endswith((".cpp", ".h")):
            n = len(d["cmds"])
            mine = [x for x in d["strs"] if x[2] == n]
            d["strs"] = [x for x in d["strs"] if x[2] != n]
            flush(d)
            d = new_desc(at); cur = None
            d["strs"] = [(k, v, 0) for k, v, _ in mine]
        if d is None:
            d = new_desc(at)
        d["strs"].append((key, s, len(d["cmds"])))

    def flush(d):
        if d and d["cmds"]:
            hdr = header(d["strs"]) or [None, None]
            cmds = []
            for c in d["cmds"].values():
                o = {"command": c["command"], "callbacks": c["callbacks"]}
                if c.get("entry_fn"):
                    o["entry_fn"] = c["entry_fn"]
                if c.get("enable_fn"):
                    o["enable_fn"] = c["enable_fn"]
                for off, (nm, dflt) in FIELDS.items():
                    v = c["fields"].get(off, dflt)
                    if v != dflt:
                        o[nm] = v
                cmds.append(o)
            descs.append({"init": hex(d["init"]), "context": hdr[0], "class": hdr[1],
                          "header": [x for x in hdr if x], "commands": cmds})

    for (c0, c1) in clusters:
        regs = {}                    # canonical reg -> value tuple
        stack = {}                   # (base reg, disp) -> value
        xmm = {}                     # xmm reg -> (lo, hi)
        fresh = {}                   # rsp-relative stores since the last call (outgoing args)
        pending_fn = None            # last code address materialised (fallback for form S)
        tmp_fn = None                # PMF of the last std::function temporary {vtbl, pmf} built on the stack
        pending_name = None          # name hashed by an inline HASH_FN call (form A)
        d = None                     # current descriptor under construction
        cur = None                   # current command record
        sp, fpabs = 0, None          # frame tracking (see the loop); stack keys are ('sp', frame offset)

        def new_desc(at):
            return {"init": at, "strs": [], "cmds": collections.OrderedDict()}

        def cmd(name, at):
            nonlocal d, tmp_fn
            tmp_fn = None
            if d is None:
                d = new_desc(at)
            c = d["cmds"].get(name)
            if c is None:
                c = d["cmds"][name] = {"command": name, "callbacks": [], "fields": {}}
            return c

        def ent(v):
            if v and v[0] == "entry" and d is not None and v[1] is d["cmds"].get(v[1]["command"]):
                return v[1]
            return None

        def fallback(c, i):
            """entry not tracked in a register: attribute to the command named last (logged)"""
            if c is not None:
                dbg("cur-fallback", hex(i.address), c["command"])
            return c

        def val(op, i):
            if op.type == X86_OP_REG:
                return regs.get(cg(i.reg_name(op.reg)))
            if op.type == X86_OP_IMM:
                return ("imm", op.imm)
            return None

        def functmp(k):
            """a {_Func_impl vtbl (data), PMF (code)} pair on the stack touching key k"""
            for a0 in ((k[0], k[1]), (k[0], k[1] - 8)):
                v0, v1 = stack.get(a0), stack.get((a0[0], a0[1] + 8))
                if v0 and v0[0] == "data" and v1 and v1[0] == "code":
                    return v1[1], a0
            return None

        def cbrec(slot, fn, tkey=None):
            """callback record; for a std::function temporary at tkey whose _Func_impl::_Do_call reads
            bound arguments (std::bind(pmf, _1, args...)), add their values"""
            cb = {"slot": hex(slot), "fn": hex(fn)}
            vt = stack.get(tkey) if tkey else None
            offs = bound(vt[1]) if vt and vt[0] == "data" else []
            if offs:
                cb["args"] = [x[1] if x and x[0] == "imm" else None
                              for x in (stack.get((tkey[0], tkey[1] + o)) for o in offs)]
            return cb

        def memkey(op, i):
            if op.type == X86_OP_MEM and op.mem.base and op.mem.index == 0:
                b = i.reg_name(op.mem.base)
                if b == "rsp":
                    return ("sp", sp + op.mem.disp)
                if b == "rbp":       # frame pointer: same frame-absolute key when the prologue was seen
                    return ("sp", fpabs + op.mem.disp) if fpabs is not None else ("rbp", op.mem.disp)
            return None

        prev_end = None
        for i in stream(c0, c1):
            ops = i.operands
            mn = i.mnemonic
            handled = False
            if m.ends.get(i.address - base) is not None and i.address != prev_end:
                # a pdata chunk not contiguous with the previous one: another function, nothing carries over
                sp, fpabs = 0, None
                regs, stack, xmm, fresh = {}, {}, {}, {}
            prev_end = i.address + i.size
            # frame tracking: sp = rsp relative to the chunk's entry; fpabs = rbp in the same terms
            if mn == "push":
                sp -= 8
            elif mn == "pop":
                sp += 8
                if i.op_str == "rbp":
                    fpabs = None
            elif mn in ("sub", "add") and ops[0].type == X86_OP_REG and i.reg_name(ops[0].reg) == "rsp" \
                    and ops[1].type == X86_OP_IMM:
                sp += -ops[1].imm if mn == "sub" else ops[1].imm
            if mn == "mov" and i.op_str in ("rax, rsp", "r11, rsp"):
                regs[cg(i.op_str[:3])] = ("sp0", sp); continue
            if mn == "mov" and i.op_str == "rbp, rsp":
                fpabs = sp; continue
            if mn == "lea" and i.reg_name(ops[0].reg) == "rbp" and ops[1].mem.base and ops[1].mem.index == 0:
                bb = i.reg_name(ops[1].mem.base)
                if bb == "rsp":
                    fpabs = sp + ops[1].mem.disp; continue
                if regs.get(cg(bb)) and regs[cg(bb)][0] == "sp0":
                    fpabs = regs[cg(bb)][1] + ops[1].mem.disp; continue
            if fpabs is not None and mn not in ("call", "push", "pop") \
                    and any(cg(i.reg_name(r)) == "rbp" for r in i.regs_access()[1]):
                fpabs = None
            if mn == "lea" and ops[1].type == X86_OP_MEM:
                r = cg(i.reg_name(ops[0].reg)); mem = ops[1].mem
                if mem.base == capstone.x86.X86_REG_RIP:
                    t = i.address + i.size + mem.disp
                    if is_code(t):
                        regs[r] = ("code", t); pending_fn = t
                    else:
                        s = astr(t)
                        regs[r] = ("str", s) if s is not None else ("data", t)
                elif memkey(ops[1], i):
                    regs[r] = ("stack",) + memkey(ops[1], i)
                elif mem.base and mem.index == 0 and mem.disp in SLOTS:
                    e = ent(regs.get(cg(i.reg_name(mem.base))))
                    regs[r] = ("slot", e, mem.disp)
                else:
                    regs[r] = None
                handled = True
            elif mn == "add" and ops[0].type == X86_OP_REG and ops[1].type == X86_OP_IMM and ops[1].imm in SLOTS \
                    and ent(regs.get(cg(i.reg_name(ops[0].reg)))):
                r = cg(i.reg_name(ops[0].reg))       # add rbx, 0x180: slot pointer for an inlined assignment
                regs[r] = ("slot", ent(regs[r]), ops[1].imm); handled = True
            elif mn == "xor" and len(ops) == 2 and ops[0].type == X86_OP_REG and ops[1].type == X86_OP_REG \
                    and ops[0].reg == ops[1].reg:
                regs[cg(i.reg_name(ops[0].reg))] = ("imm", 0); handled = True
            elif mn in ("mov", "movzx") and len(ops) == 2 and ops[0].type == X86_OP_REG:
                r = cg(i.reg_name(ops[0].reg))
                if ops[1].type == X86_OP_REG:
                    v = regs.get(cg(i.reg_name(ops[1].reg)))
                    if ent(regs.get(r)) and v == ("imm", 0):
                        pass         # null-allocation path of form A (linear sweep artefact): keep the entry
                    else:
                        regs[r] = v
                elif ops[1].type == X86_OP_IMM:
                    regs[r] = ("imm", ops[1].imm)
                else:
                    k = memkey(ops[1], i)
                    regs[r] = stack.get(k) if k else None
                handled = True
            elif mn in ("mov", "or") and len(ops) == 2 and ops[0].type == X86_OP_MEM:
                mem = ops[0].mem
                v = val(ops[1], i)
                k = memkey(ops[0], i)
                if mem.base == capstone.x86.X86_REG_RIP:
                    if mn == "mov" and v and v[0] == "str":          # static descriptor header
                        add_str(("rip", i.address + i.size + mem.disp), v[1], i.address)
                elif k:
                    if mn == "mov":
                        stack[k] = v
                        if k[0] == "sp":
                            fresh[k[1] - sp] = v
                        if v and v[0] == "code":
                            pending_fn = v[1]
                        tmp_fn = functmp(k) or tmp_fn
                elif mem.base and mem.index == 0:
                    br = cg(i.reg_name(mem.base))
                    e = ent(regs.get(br))
                    if mn == "mov" and v and v[0] == "str" and mem.disp == 8 and \
                            (pending_name == v[1] or (regs.get(br) or ("",))[0] == "alloc"):
                        # form A: name store into the freshly allocated entry; tag every alias
                        c = cmd(v[1], i.address)
                        tok = regs.get(br)
                        for rr in list(regs):
                            if rr == br or (tok and tok[0] in ("ret", "alloc") and regs[rr] == tok):
                                regs[rr] = ("entry", c)
                        cur = c
                    elif e is not None and mem.disp in FIELDS and v and v[0] == "imm":
                        x = v[1] if ops[0].size != 4 or v[1] < 0x80000000 else v[1] - 0x100000000
                        if mn == "or":
                            e["fields"][mem.disp] = e["fields"].get(mem.disp, 0) | x
                        else:
                            e["fields"][mem.disp] = x
                    elif e is not None and mem.disp < 0x40 and mem.disp not in (0, 8, 0x10, 0x18, 0x38):
                        dbg("store", hex(i.address), e["command"], i.op_str, v)
                    elif e is not None and mem.disp - 0x38 in SLOTS and v is not None and v != ("imm", 0) \
                            and mn == "mov":
                        # form I on [E + slot + 0x38] directly (impl pointer of the slot's std::function)
                        if tmp_fn:
                            cb = cbrec(mem.disp - 0x38, *tmp_fn)
                            if cb not in e["callbacks"]:
                                e["callbacks"].append(cb)
                        else:
                            dbg("inline-swap-unresolved", hex(i.address), e["command"], i.op_str)
                    elif e is not None and mem.disp == 0x38 and v and v[0] == "code":
                        e["enable_fn"] = hex(v[1])      # CQInputBindManager::ResolveBindings asks it first
                    elif mn == "mov" and mem.disp == 0x38 and regs.get(br) and regs[br][0] == "slot" \
                            and v != ("imm", 0):
                        # form I: std::function move-assignment inlined; the impl pointer lands in slot+0x38
                        e2 = regs[br][1] or fallback(cur, i)
                        if e2 is not None and tmp_fn:
                            cb = cbrec(regs[br][2], *tmp_fn)
                            if cb not in e2["callbacks"]:
                                e2["callbacks"].append(cb)
                        else:
                            dbg("inline-swap-unresolved", hex(i.address), e2 and e2["command"], tmp_fn)
                    elif mn == "mov" and v and v[0] == "str" and mem.disp in (0x10, 0x18, 0x20) and e is None \
                            and br not in STACK:
                        # descriptor built by a constructor ([this+0x10] context, +0x18 class, +0x20 file)
                        add_str(("reg", mem.disp), v[1], i.address)
                handled = True
            elif mn in ("movups", "movaps", "movdqa", "movdqu") and len(ops) == 2:
                if ops[0].type == X86_OP_REG:
                    k = memkey(ops[1], i)
                    xmm[i.reg_name(ops[0].reg)] = (stack.get(k), stack.get((k[0], k[1] + 8))) if k else \
                        xmm.get(i.reg_name(ops[1].reg)) if ops[1].type == X86_OP_REG else None
                else:
                    k = memkey(ops[0], i)
                    x = xmm.get(i.reg_name(ops[1].reg)) if ops[1].type == X86_OP_REG else None
                    if k:
                        stack[k] = x[0] if x else None
                        stack[(k[0], k[1] + 8)] = x[1] if x else None
                        tmp_fn = functmp(k) or tmp_fn
                        if k[0] == "sp":
                            fresh[k[1] - sp] = stack[k]; fresh[k[1] - sp + 8] = stack[(k[0], k[1] + 8)]
                handled = True
            elif mn in ("movsd", "movq") and len(ops) == 2 and (ops[0].type == X86_OP_MEM or ops[1].type == X86_OP_MEM):
                # 8-byte moves through xmm: how bound arguments get packed into a std::function temporary
                if ops[0].type == X86_OP_REG:
                    k = memkey(ops[1], i)
                    xmm[i.reg_name(ops[0].reg)] = (stack.get(k), None) if k else None
                else:
                    k = memkey(ops[0], i)
                    x = xmm.get(i.reg_name(ops[1].reg)) if ops[1].type == X86_OP_REG else None
                    if k:
                        stack[k] = x[0] if x else None
                handled = True
            elif mn == "call":
                t = ops[0].imm if ops and ops[0].type == X86_OP_IMM else None
                ret = ("ret", i.address)
                if (regs.get("rcx") or ("",))[0] == "alloc" and (regs.get("rdx") or ("",))[0] == "str":
                    # CBindableCommand<T>(mem, "Name") constructed out of line on a 0x240 allocation
                    cur = cmd(regs["rdx"][1], i.address)
                    ret = ("entry", cur)
                if ("imm", ENTRY_SIZE) in (regs.get("rcx"), regs.get("rdx")):
                    ret = ("alloc", i.address)   # g_pMemAlloc->Alloc(0x240) / operator new(0x240): an entry
                if t in (HASH, HASHSTR):
                    v = regs.get("rcx"); sd = regs.get("r8" if t == HASH else "rdx")
                    if v and v[0] == "str" and sd == ("imm", SEED):
                        pending_name = v[1]
                elif t is not None and (callee(t) or ("",))[0] == "find":
                    v = ("str", callee(t)[1]) if callee(t)[1] else regs.get("rdx")
                    if v and v[0] == "str":
                        cur = cmd(v[1], i.address)
                        cur["entry_fn"] = hex(t)
                        ret = ("entry", cur)
                elif t == SWAP:
                    v = regs.get("rdx"); fo = regs.get("rcx")
                    if v and v[0] == "slot":
                        e = v[1] or fallback(cur, i)
                        fn = stack.get((fo[1], fo[2] + 8)) if fo and fo[0] == "stack" else None
                        if not (fn and fn[0] == "code"):
                            fn = ("code", pending_fn) if pending_fn else None
                            dbg("swap-fallback", hex(i.address), e and e["command"], fn)
                        if e is not None and fn:
                            e["callbacks"].append(cbrec(v[2], fn[1], fo[1:] if fo and fo[0] == "stack" else None))
                        elif fn:
                            dbg("swap-unattributed", hex(i.address), hex(fn[1]))
                        pending_fn = None
                elif t is not None and assigner(t) and regs.get("rcx") and regs["rcx"][0] == "slot" and regs.get("rdx") \
                        and regs["rdx"][0] == "stack" and (stack.get(regs["rdx"][1:]) or ("",))[0] == "code":
                    # form O: slot.operator=(pmf) out of line: rcx = E + slot, rdx = &pmf
                    e = regs["rcx"][1] or fallback(cur, i)
                    if e is not None:
                        e["callbacks"].append({"slot": hex(regs["rcx"][2]), "fn": hex(stack[regs["rdx"][1:]][1]),
                                               "setter": hex(t) if t else None})
                elif t is not None and callee(t) and callee(t)[0] == "setter":
                    info = callee(t)[1]
                    e = ent(regs.get("rcx")) or fallback(cur, i)
                    r8 = regs.get("r8")
                    fn = None
                    if r8 and r8[0] == "code":
                        fn = r8[1]
                    elif r8 and r8[0] == "stack":
                        x = stack.get((r8[1], r8[2]))
                        fn = x[1] if x and x[0] == "code" else None
                    if info.get("indexed"):
                        kv = regs.get("rdx")
                        slot = 0x40 + 0x40 * kv[1] if kv and kv[0] == "imm" and 0 <= kv[1] <= 7 else None
                    else:
                        slot = info["slot"]
                    if e is not None and fn and slot is not None:
                        cb = {"slot": hex(slot), "fn": hex(fn), "setter": hex(t)}
                        args = []
                        if info["r9"]:
                            args.append(regs.get("r9"))
                        for k in info["stack_args"]:
                            args.append(fresh.get(0x20 + 8 * k))
                        if args:
                            cb["args"] = [x[1] if x and x[0] == "imm" else None for x in args]
                        e["callbacks"].append(cb)
                        pending_fn = None
                        ret = ("entry", e)        # every setter returns the entry (mov rax, rbx)
                    else:
                        dbg("setter-unresolved", hex(i.address), hex(t), e and e["command"], r8, slot)
                for r in VOLATILE:
                    regs.pop(r, None)
                regs["rax"] = ret
                fresh = {}
                handled = True
            if not handled:
                try:
                    _, wr = i.regs_access()
                except capstone.CsError:
                    wr = []
                for r in wr:
                    n = cg(i.reg_name(r))
                    if n in regs:
                        regs[n] = None
                    if i.reg_name(r).startswith("xmm"):
                        xmm.pop(i.reg_name(r), None)
        flush(d)
    # ---- polled commands: GetCommandValue(target, MurmurHash2(lower(name))) with the hash as an immediate
    POLL = {int(x, 16) for x in a.poll.split(",") if x}
    byhash = collections.defaultdict(list)
    for d in descs:
        for c in d["commands"]:
            byhash[murmur2(c["command"].lower().encode())].append(c)
    for q, t in calls:
        if t not in POLL:
            continue
        for back in range(5, 96):          # mov edx, imm32 (BA xx xx xx xx) decoding exactly up to the call,
            o = q - back - base            # with nothing in between writing rdx or calling out
            if img[o] != 0xBA:
                continue
            ins = list(md.disasm(img[o:q - base], q - back))
            if ins and ins[0].mnemonic == "mov" and ins[0].op_str.startswith("edx, ") and \
                    ins[-1].address + ins[-1].size == q and \
                    not any(x.mnemonic == "call" or any(cg(x.reg_name(r)) == "rdx" for r in x.regs_access()[1])
                            for x in ins[1:]):
                for c in byhash.get(ins[0].operands[1].imm & 0xffffffff, []):
                    f = chunk(q)
                    c.setdefault("polled_by", [])
                    if f and hex(f[0]) not in c["polled_by"]:
                        c["polled_by"].append(hex(f[0]))
                if byhash.get(ins[0].operands[1].imm & 0xffffffff):
                    break                  # (an imm32 may itself contain a BA byte: keep looking otherwise)
    slots = collections.Counter(cb["slot"] for d in descs for c in d["commands"] for cb in c["callbacks"])
    with open(a.out, "w", newline="\n") as f:     # LF on every platform: byte-identical reruns
        json.dump({"dll": a.dll, "descriptors": descs,
                   "slot_histogram": dict(sorted(slots.items(), key=lambda kv: int(kv[0], 16)))}, f, indent=1)

    def kind(c):
        if c["callbacks"]:
            return "handler"
        if c.get("modifier", -1) != -1:
            return "modifier"
        return "polled" if c.get("polled_by") else "declared"
    cnt = collections.Counter(kind(c) for d in descs for c in d["commands"])
    fns = {cb["fn"] for d in descs for c in d["commands"] for cb in c["callbacks"]}
    print(f"{len(descs)} descriptors, {sum(cnt.values())} commands: {cnt['handler']} with handlers "
          f"({len(fns)} distinct functions), {cnt['modifier']} modifiers, {cnt['polled']} polled, "
          f"{cnt['declared']} declared only; slots {dict(slots)}")
    for d in descs:
        un = [f"{c['command']}({kind(c)})" for c in d["commands"] if kind(c) in ("polled", "declared")]
        print(f"  {d['init']} {d['context']!s:30} {d['class']!s:32} {len(d['commands']):4}"
              + (f"  no handler: {' '.join(un)}" if un else ""))

if __name__ == "__main__":
    main()
