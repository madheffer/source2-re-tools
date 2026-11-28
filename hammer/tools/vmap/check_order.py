"""check_order.py -- verify Hammer's binary DMX element order and string-table order on real .vmap files.

Usage:
    python tools/vmap/check_order.py <file.vmap> [more.vmap ...]

Rules checked (docs/re/DOCUMENT.md section 3, "Ordering rules"):
  * element order = preorder DFS from the root (element 0), following each element's attributes in
    REVERSE creation order (the body lists them forward), element arrays in index order, each element once;
    the prefix element is reached as if it were the root's last attribute "$prefix_attribute$" (element 1).
  * string table = per element in element order: type name, element name, then attribute names in reverse
    creation order, each string value right after its attribute name; first occurrence only. The table also
    holds "name" (attribute 0, kept in the header not the body) and "$prefix_attribute$"; those two are
    ignored in the comparison.
Verified exact (2026-11-16) on toolscene_default.vmap, template_defuse.vmap and three c2m2 maps
(up to 40,726 elements). Read-only.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dmx_read import parse  # noqa: E402

IGN = ('$prefix_attribute$', 'name')


def element_order(els):
    def refs(i):
        e = els[i]
        at = e[3][::-1]
        if i == 0: at = [('$prefix_attribute$', 1, ('E', 1))] + at
        out = []
        for a, t, v in at:
            if t == 1 and v[1] >= 0: out.append(v[1])
            elif t == 33: out.extend(x[1] for x in v if x[1] >= 0)
        return out
    order, seen, st = [], set(), [0]
    while st:
        j = st.pop()
        if j in seen: continue
        seen.add(j); order.append(j)
        st.extend(reversed(refs(j)))
    return order


def string_order(els):
    order, seen = [], set()
    def add(s):
        if s not in seen: seen.add(s); order.append(s)
    for e in els:
        add(e[0]); add(e[1])
        for a, t, v in e[3][::-1]:
            add(a)
            if t == 5: add(v)
    return order


def check(path):
    hdr, pre, strs, els = parse(open(path, 'rb').read())
    eo = element_order(els)
    e_ok = eo == list(range(len(els)))
    want = [s for s in strs if s not in IGN]
    got = [s for s in string_order(els) if s not in IGN]
    s_ok = want == got
    mm = next((i for i, (x, y) in enumerate(zip(want, got)) if x != y), None)
    print('%s: elements %d order %s; strings %d order %s%s' % (
        os.path.basename(path), len(els), 'OK' if e_ok else 'MISMATCH', len(strs),
        'OK' if s_ok else 'MISMATCH', '' if s_ok else ' first diff at %s' % mm))
    return e_ok and s_ok


if __name__ == '__main__':
    if len(sys.argv) < 2: print(__doc__); sys.exit(1)
    sys.exit(0 if all([check(p) for p in sys.argv[1:]]) else 1)
