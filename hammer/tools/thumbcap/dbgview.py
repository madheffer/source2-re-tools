# dbgview.py <dbg.txt> <lo> <hi>: traced register changes for instructions lo..hi (values as floats)
import struct, ast, sys
lo, hi = int(sys.argv[2]), int(sys.argv[3])
for l in open(sys.argv[1]):
    p = l.split(' ', 4)
    if len(p) < 5 or not p[0].isdigit(): continue
    step, ins, name, typ, vals = int(p[0]), int(p[1]), p[2], p[3], ast.literal_eval(p[4])
    if typ.endswith('Unknown'): vals = [round(struct.unpack('<f', struct.pack('<I', v & 0xffffffff))[0], 6) for v in vals]
    if lo <= ins <= hi: print(step, ins, name, vals)
