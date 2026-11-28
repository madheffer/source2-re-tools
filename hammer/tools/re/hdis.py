"""hdis.py <dll> <addr hex> [--n <max insns>] [--names <names.json>...] -- disassemble the function containing addr.

Function bounds come from .pdata (chained unwind pieces included when contiguous).
Each instruction is annotated with: the import it calls, the string a lea points at,
and the name of the function it calls (from harvested/manual name files; by default
names/<dll stem>.json and names/manual.json next to this script).
"""
import argparse, bisect, json, os, struct, capstone, pefile
from capstone.x86 import X86_OP_MEM, X86_OP_IMM

HERE = os.path.dirname(os.path.abspath(__file__))


class Module:
    def __init__(self, path, name_files=None):
        self.pe = pe = pefile.PE(path, fast_load=True)
        pe.parse_data_directories([pefile.DIRECTORY_ENTRY[d] for d in (
            "IMAGE_DIRECTORY_ENTRY_IMPORT", "IMAGE_DIRECTORY_ENTRY_EXCEPTION", "IMAGE_DIRECTORY_ENTRY_EXPORT")])
        self.base = pe.OPTIONAL_HEADER.ImageBase
        self.img = pe.get_memory_mapped_image()
        self.imp = {}
        for d in getattr(pe, "DIRECTORY_ENTRY_IMPORT", []):
            for i in d.imports:
                self.imp[i.address - self.base] = (d.dll.decode().split(".")[0] + "!" + (i.name.decode() if i.name else "#%d" % i.ordinal))
        ents = sorted((e.struct.BeginAddress, e.struct.EndAddress) for e in pe.DIRECTORY_ENTRY_EXCEPTION)
        self.starts = [s for s, _ in ents]
        self.ends = {s: t for s, t in ents}
        self.names = {}
        stem = os.path.splitext(os.path.basename(path))[0]
        files = name_files or [os.path.join(HERE, "names", stem + ".json"), os.path.join(HERE, "names", "manual.json")]
        for f in files:
            if os.path.exists(f):
                j = json.load(open(f))
                for e in j.get("functions", j if isinstance(j, list) else []):
                    self.names[int(e["addr"], 16)] = e["name"]
                for k, v in (j.get("labels", {}) if isinstance(j, dict) else {}).items():
                    self.names[int(k, 16)] = v

    def func(self, va):
        r = va - self.base
        i = bisect.bisect_right(self.starts, r) - 1
        s = self.starts[i]
        e = self.ends[s]
        # follow contiguous pdata pieces (hot/cold split chunks sit elsewhere; we stop at gaps)
        j = i + 1
        while j < len(self.starts) and self.starts[j] == e and (self.base + self.starts[j]) not in self.names:
            # only merge when the next entry is a chained continuation (heuristic: no separate name)
            break
        return self.base + s, self.base + e

    def cstr(self, va, n=120):
        o = va - self.base
        if not (0 <= o < len(self.img)):
            return None
        end = self.img.find(b"\0", o, o + 400)
        b = self.img[o:end] if end > o else b""
        if len(b) >= 2 and all(32 <= c < 127 for c in b):
            s = b.decode()
            return s if len(s) <= n else s[:n] + "..."
        # UTF-16
        end = o
        while end + 1 < len(self.img) and end - o < 400 and self.img[end:end + 2] != b"\0\0":
            end += 2
        try:
            s = self.img[o:end].decode("utf-16le")
            if len(s) >= 2 and s.isprintable():
                return "L" + s[:n]
        except Exception:
            pass
        return None

    def name(self, va):
        return self.names.get(va)

    def note(self, va):
        if va - self.base in self.imp:
            return self.imp[va - self.base]
        n = self.name(va)
        if n:
            return n
        s = self.cstr(va)
        if s is not None:
            return repr(s)
        return None

    def disasm(self, start, end, limit=100000):
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64); md.detail = True
        code = self.img[start - self.base:end - self.base]
        out = []
        for k, i in enumerate(md.disasm(code, start)):
            if k >= limit:
                break
            note = None
            for op in i.operands:
                if op.type == X86_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
                    t = i.address + i.size + op.mem.disp
                    note = self.note(t) or hex(t)
                    if i.mnemonic in ("call", "jmp") and t - self.base in self.imp:
                        note = self.imp[t - self.base]
                elif op.type == X86_OP_IMM and i.mnemonic in ("call", "jmp") or (op.type == X86_OP_IMM and i.mnemonic.startswith("j")):
                    t = op.imm
                    n = self.name(t)
                    if n:
                        note = n
            out.append((i.address, i.mnemonic, i.op_str, note))
        return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dll"); ap.add_argument("addr"); ap.add_argument("--n", type=int, default=400)
    ap.add_argument("--names", nargs="*"); ap.add_argument("--end")
    a = ap.parse_args()
    m = Module(a.dll, a.names)
    va = int(a.addr, 16)
    s, e = m.func(va)
    if a.end:
        s, e = va, int(a.end, 16)
    print(f"; function {s:x}-{e:x} {m.name(s) or ''}")
    for ad, mn, op, note in m.disasm(s, e, a.n):
        print(f"{ad:x}: {mn:8} {op}" + (f"   ; {note}" if note else ""))


if __name__ == "__main__":
    main()
