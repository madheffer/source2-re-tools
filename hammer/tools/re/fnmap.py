"""fnmap.py -- map every function and data address of one build of a DLL onto the next build.

    python fnmap.py <old.dll> <new.dll> [--out map.json]
    python fnmap.py <old.dll> <new.dll> --addr 0x1808ce7e0 0x181df3e30 ...

Matching (PE-only, see pe_image.py for the fingerprints), repeated until nothing changes:
  1. exact     the masked-bytes fingerprint is unique in both builds;
  2. refs      a matched pair whose references line up (identical kinds/strings/imports in the same
               order; for changed functions, the aligned runs of that sequence) pairs up its code and
               data targets. A target pair is taken only when every vote agrees;
  3. strings   the ordered string/import set of a still-unmatched function is unique in both builds;
  4. order     MSVC keeps link order: between two matched neighbours, unmatched runs of equal length
               whose sizes agree are paired in order.
Each pair records how it was found and whether the function is byte-identical modulo addresses
(`same`). A function that matched but changed is the one whose decompile must be re-read: its
behaviour may differ.

translate(old_va) maps any address: inside a function by offset (identical functions) or by
aligned instruction (changed ones); data via the paired references, else by the shift shared by its
nearest mapped neighbours.
"""
import argparse
import bisect
import collections
import difflib
import json
import os
import pickle
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pe_image  # noqa: E402

CACHE_VER = 7


def load_image(path, cache_dir=None):
    """Analyzed Image, cached by file SHA-256 under cache_dir (default tools/re/out/fncache)."""
    import hashlib
    cache_dir = cache_dir or os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "fncache")
    h = hashlib.sha256(open(path, "rb").read()).hexdigest()[:24]
    cp = os.path.join(cache_dir, "%s_v%d.pkl" % (h, CACHE_VER))
    im = pe_image.Image(path)
    if os.path.exists(cp):
        with open(cp, "rb") as f:
            st = pickle.load(f)
        for c in st:
            ch = pe_image.Chunk(c[0], c[1], c[2], c[3])
            ch.norm, ch.refs, ch.ninsn, ch.tokens = c[4], c[5], c[6], c[7]
            im.chunks.append(ch)
            im.by_start[ch.start] = ch
        im._starts = [c.start for c in im.chunks]
        im.analyzed = True
    else:
        im.analyze()
        os.makedirs(cache_dir, exist_ok=True)
        with open(cp, "wb") as f:
            pickle.dump([(c.start, c.end, c.parent, c.leaf, c.norm, c.refs, c.ninsn, c.tokens) for c in im.chunks], f)
    im.sha256 = h
    return im


def _refkey(r):
    return r[1] if r[1] in "cd" else r[1] + ":" + r[2]


class FnMap:
    def __init__(self, a, b, log=print):
        self.a, self.b, self.log = a, b, log
        self.fwd = {}       # old chunk start -> new chunk start
        self.rev = {}
        self.how = {}       # old start -> method
        self.dfwd = {}      # old data rva -> new data rva
        self.drev = {}
        self.dhow = {}
        self._same_cache = {}

    # ---- pairing ----------------------------------------------------------------------------
    def _pair(self, x, y, how):
        if x in self.fwd or y in self.rev:
            return False
        self.fwd[x], self.rev[y], self.how[x] = y, x, how
        return True

    def _dpair(self, x, y, how):
        if x in self.dfwd or y in self.drev:
            return False
        self.dfwd[x], self.drev[y], self.dhow[x] = y, x, how
        return True

    def run(self):
        a, b = self.a, self.b
        t0 = time.time()
        ca = collections.Counter(c.norm for c in a.chunks)
        cb = collections.Counter(c.norm for c in b.chunks)
        bnorm = {c.norm: c.start for c in b.chunks if cb[c.norm] == 1}
        for c in a.chunks:
            if ca[c.norm] == 1 and c.norm in bnorm:
                self._pair(c.start, bnorm[c.norm], "exact")
        self.log("  exact: %d/%d" % (len(self.fwd), len(a.chunks)))
        for it in range(8):
            before = len(self.fwd) + len(self.dfwd)
            self._propagate()
            self._strings()
            self._order()
            self.log("  pass %d: functions %d, data %d" % (it + 1, len(self.fwd), len(self.dfwd)))
            if len(self.fwd) + len(self.dfwd) == before:
                break
        self.log("  matched %d/%d functions (%.1f%%), %d data refs, %.0fs" % (
            len(self.fwd), len(a.chunks), 100.0 * len(self.fwd) / max(1, len(a.chunks)), len(self.dfwd), time.time() - t0))
        self._rtti_anchors()
        self._dsorted = sorted(self.dfwd.items())
        self._fsorted = sorted(self.fwd.items())
        return self

    def _rtti_anchors(self):
        """Vtables found by class name in both builds: pair the unpaired ones, record any pair the
        references made that disagrees (a wrong map)."""
        va, vb = self.a.rtti_vtables(), self.b.rtti_vtables()
        self.rtti_conflicts, n = [], 0
        for name, xs in va.items():
            ys = vb.get(name)
            if not ys or len(ys) != len(xs):
                continue
            for x, y in zip(xs, ys):
                if x in self.dfwd:
                    if self.dfwd[x] != y:
                        self.rtti_conflicts.append((name, x, self.dfwd[x], y))
                elif self._dpair(x, y, "rtti"):
                    n += 1
        self.log("  rtti: %d vtables added as anchors, %d conflicts" % (n, len(self.rtti_conflicts)))

    def _ref_pairs(self, ra, rb):
        """Aligned (ref_a, ref_b) pairs between two reference lists."""
        ka, kb = [_refkey(r) for r in ra], [_refkey(r) for r in rb]
        if ka == kb:
            return list(zip(ra, rb))
        out = []
        sm = difflib.SequenceMatcher(None, ka, kb, autojunk=False)
        for blk in sm.get_matching_blocks():
            if blk.size >= 2 or (blk.size == 1 and ka[blk.a] not in ("c", "d")):
                out.extend(zip(ra[blk.a:blk.a + blk.size], rb[blk.b:blk.b + blk.size]))
        return out

    def _propagate(self):
        a, b = self.a, self.b
        votes = collections.defaultdict(collections.Counter)
        dvotes = collections.defaultdict(collections.Counter)
        for x, y in list(self.fwd.items()):
            cx, cy = a.by_start[x], b.by_start[y]
            for (_, kx, tx), (_, ky, ty) in self._ref_pairs(cx.refs, cy.refs):
                if kx != ky:
                    continue
                if kx == "c":
                    if tx in a.by_start and ty in b.by_start:
                        votes[tx][ty] += 1
                elif kx == "d":
                    dvotes[tx][ty] += 1
        rv = collections.defaultdict(set)
        for tx, cnt in votes.items():
            if len(cnt) == 1:
                rv[next(iter(cnt))].add(tx)
        for tx, cnt in votes.items():
            if tx in self.fwd or len(cnt) != 1:
                continue
            ty = next(iter(cnt))
            if len(rv[ty]) == 1:
                self._pair(tx, ty, "refs")
        drv = collections.defaultdict(set)
        for tx, cnt in dvotes.items():
            if len(cnt) == 1:
                drv[next(iter(cnt))].add(tx)
        for tx, cnt in dvotes.items():
            if tx in self.dfwd or len(cnt) != 1:
                continue
            ty = next(iter(cnt))
            if len(drv[ty]) == 1:
                self._dpair(tx, ty, "refs")

    def _strings(self):
        def key(c):
            return "\x01".join(c.tokens) if c.tokens and len(c.tokens) >= 1 and any(t[0] == "s" for t in c.tokens) else None
        ua = collections.defaultdict(list)
        ub = collections.defaultdict(list)
        for c in self.a.chunks:
            if c.start not in self.fwd:
                k = key(c)
                if k:
                    ua[k].append(c.start)
        for c in self.b.chunks:
            if c.start not in self.rev:
                k = key(c)
                if k:
                    ub[k].append(c.start)
        for k, xs in ua.items():
            ys = ub.get(k)
            if ys and len(xs) == 1 and len(ys) == 1:
                self._pair(xs[0], ys[0], "strings")

    def _order(self):
        a, b = self.a, self.b
        sa = [c.start for c in a.chunks]
        sb = [c.start for c in b.chunks]
        ib = {s: i for i, s in enumerate(sb)}
        anchors = [(i, ib[self.fwd[s]]) for i, s in enumerate(sa) if s in self.fwd]
        for (i0, j0), (i1, j1) in zip(anchors, anchors[1:]):
            if j1 <= j0 or i1 - i0 < 2:
                continue
            ga = [sa[k] for k in range(i0 + 1, i1) if sa[k] not in self.fwd]
            gb = [sb[k] for k in range(j0 + 1, j1) if sb[k] not in self.rev]
            if not ga or len(ga) != len(gb):
                continue
            ok = all(0.5 <= max(1, b.by_start[y].size) / max(1, a.by_start[x].size) <= 2.0 for x, y in zip(ga, gb))
            if ok:
                for x, y in zip(ga, gb):
                    self._pair(x, y, "order")

    # ---- queries ----------------------------------------------------------------------------
    def same(self, x):
        """True when the function is unchanged apart from addresses."""
        y = self.fwd.get(x)
        if y is None:
            return False
        ca, cb = self.a.by_start[x], self.b.by_start[y]
        if ca.norm == cb.norm:
            return True
        if ca.size != cb.size or ca.tokens != cb.tokens:
            return False
        if x not in self._same_cache:
            self._same_cache[x] = self._rva_words_only(ca, cb)
        return self._same_cache[x]

    def _rva_words_only(self, ca, cb):
        """Every differing byte lies in a 4-byte word that is an image RVA in both builds whose
        old value maps onto the new one (embedded RVA tables the masks cannot see)."""
        na, nb = self.a.normbytes(ca), self.b.normbytes(cb)
        a, b = self.a, self.b
        i, n = 0, len(na)
        while i < n:
            if na[i] == nb[i]:
                i += 1
                continue
            ok = False
            for k in range(max(0, i - 3), min(i, n - 4) + 1):
                va = int.from_bytes(na[k:k + 4], "little")
                vb = int.from_bytes(nb[k:k + 4], "little")
                if 0x1000 <= va < a.size_of_image and 0x1000 <= vb < b.size_of_image and self._maps(va, vb):
                    ok = True
                    i = k + 4
                    break
            if not ok:
                return False
        return True

    def _maps(self, ra, rb):
        c = self.a.containing(ra) or self.a.by_start.get(ra)
        if c is not None and c.start in self.fwd:
            return self.fwd[c.start] + (ra - c.start) == rb
        if ra in self.dfwd:
            return self.dfwd[ra] == rb
        return self.a.section_of(ra) == self.b.section_of(rb)

    def _insn_offsets(self, im, c):
        out = []
        o = im.off(c.start)
        buf = bytes(im.data[o:o + c.size])
        for addr, size, mnem, ops in im._md_lite().disasm_lite(buf, c.start):
            out.append((addr - c.start, mnem))
        return out

    def translate(self, va):
        """(new_va or None, method). method: fn-same | fn-start | fn-insn | data-ref | data-shift | code-shift | unmapped."""
        a, b = self.a, self.b
        x = a.rva(va)
        c = a.containing(x) or a.by_start.get(x)
        if c is not None:
            y = self.fwd.get(c.start)
            if y is not None:
                off = x - c.start
                if off == 0:
                    return b.va(y), "fn-same" if self.same(c.start) else "fn-start"
                if self.same(c.start):
                    return b.va(y + off), "fn-same"
                ia, ibb = self._insn_offsets(a, c), self._insn_offsets(b, b.by_start[y])
                sm = difflib.SequenceMatcher(None, [m for _, m in ia], [m for _, m in ibb], autojunk=False)
                pos = {o: k for k, (o, _) in enumerate(ia)}
                if off in pos:
                    k = pos[off]
                    for blk in sm.get_matching_blocks():
                        if blk.a <= k < blk.a + blk.size:
                            return b.va(y + ibb[blk.b + (k - blk.a)][0]), "fn-insn"
                return None, "unmapped"
        if x in self.dfwd:
            return b.va(self.dfwd[x]), "data-ref"
        table = self._dsorted if not a.is_code(x) else [(p, q) for p, q in self._fsorted]
        keys = [p for p, _ in table]
        i = bisect.bisect_right(keys, x)
        lo = table[i - 1] if i > 0 else None
        hi = table[i] if i < len(table) else None
        if lo and hi and (lo[1] - lo[0]) == (hi[1] - hi[0]) and a.section_of(lo[0]) == a.section_of(hi[0]) == a.section_of(x):
            return b.va(x + lo[1] - lo[0]), "data-shift" if not a.is_code(x) else "code-shift"
        return None, "unmapped"

    def to_json(self):
        return {
            "old": {"path": os.path.basename(self.a.path), "sha256": getattr(self.a, "sha256", "")},
            "new": {"path": os.path.basename(self.b.path), "sha256": getattr(self.b, "sha256", "")},
            "functions": [[hex(self.a.va(x)), hex(self.b.va(y)), self.how[x], self.same(x)] for x, y in sorted(self.fwd.items())],
            "data": [[hex(self.a.va(x)), hex(self.b.va(y)), self.dhow[x]] for x, y in sorted(self.dfwd.items())],
        }


def _md_lite(self):
    import capstone
    if not hasattr(self, "_mdl"):
        self._mdl = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    return self._mdl


pe_image.Image._md_lite = _md_lite


def build_map(old, new, log=print):
    a, b = load_image(old), load_image(new)
    log("  %s: %d chunks; %s: %d chunks" % (os.path.basename(old), len(a.chunks), os.path.basename(new), len(b.chunks)))
    return FnMap(a, b, log).run()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--out")
    ap.add_argument("--addr", nargs="*")
    args = ap.parse_args()
    m = build_map(args.old, args.new)
    if args.out:
        with open(args.out, "w") as f:
            json.dump(m.to_json(), f)
    for s in args.addr or []:
        v, how = m.translate(int(s, 16))
        print(s, "->", hex(v) if v else None, how)


if __name__ == "__main__":
    main()
