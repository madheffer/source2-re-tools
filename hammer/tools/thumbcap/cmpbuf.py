# cmpbuf.py <web.bin> <captured.bin> [limit] [lo-hi hex range]: 16-byte rows whose words differ (float within 1e-5 rel, ints exact)
import struct, sys
a = open(sys.argv[1], 'rb').read(); b = open(sys.argv[2], 'rb').read(); lim = int(sys.argv[3]) if len(sys.argv) > 3 else 60
lo, hi = (int(x, 16) for x in sys.argv[4].split('-')) if len(sys.argv) > 4 else (0, 1 << 30)
def same(x, y):
    if x == y: return True
    fx, fy = struct.unpack('<f', struct.pack('<I', x))[0], struct.unpack('<f', struct.pack('<I', y))[0]
    tiny = lambda v: v != 0 and abs(v) < 1e-30
    if tiny(fx) or tiny(fy): return False
    return abs(fx - fy) <= 1e-5 * max(1, abs(fy))
n = min(len(a), len(b)); shown = 0
fmt = lambda w: ('i%d' % w if w < 1 << 20 else '%.6g' % struct.unpack('<f', struct.pack('<I', w))[0])
for o in range(max(0, lo), min(n, hi), 16):
    wa = struct.unpack_from('<4I', a, o); wb = struct.unpack_from('<4I', b, o)
    if all(same(x, y) for x, y in zip(wa, wb)): continue
    print(hex(o), 'web', [fmt(w) for w in wa], '| cap', [fmt(w) for w in wb]); shown += 1
    if shown >= lim: break
print('sizes', len(a), len(b))
