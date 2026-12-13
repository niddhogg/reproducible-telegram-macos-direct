#!/usr/bin/env python3
"""Compare every function of two arm64 thin binaries word by word (paired by LC_FUNCTION_STARTS index), ignoring the
address fields of PC-relative and page-offset instructions (so a shift of code after one differing function is not
counted). Reports functions with any other difference. usage: armcmp.py OURS_THIN REF_THIN OURS_UNSTRIPPED [SKIP_INDEX...]"""
import os, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from refoff import fstarts, BASE
A = open(sys.argv[1], 'rb').read(); B = open(sys.argv[2], 'rb').read()
a = fstarts(sys.argv[1]); b = fstarts(sys.argv[2]); skip = {int(x) for x in sys.argv[4:]}
def mask(w):
    if (w & 0x7C000000) == 0x14000000: return w & 0xFC000000          # B, BL
    if (w & 0x1F000000) == 0x10000000: return w & 0x9F00001F          # ADR, ADRP
    if (w & 0xFF000010) == 0x54000000: return w & 0xFF00001F          # B.cond
    if (w & 0x7E000000) == 0x34000000: return w & 0xFF00001F          # CBZ, CBNZ
    if (w & 0x7E000000) == 0x36000000: return w & 0xFFF8001F          # TBZ, TBNZ
    if (w & 0x3B000000) == 0x18000000: return w & 0xFF00001F          # LDR literal
    if (w & 0x7F800000) == 0x11000000: return w & 0xFFC003FF          # ADD/ADDS imm (page offsets)
    if (w & 0x3B000000) == 0x39000000: return w & 0xFFC003FF          # LDR/STR unsigned imm (page offsets)
    return w
bad = []
for i in range(len(a) - 1):
    if i in skip: continue
    sa, sb = a[i + 1] - a[i], b[i + 1] - b[i]
    n = min(sa, sb) // 4 * 4
    x = A[a[i]:a[i] + n]; y = B[b[i]:b[i] + n]
    if x == y: continue
    wx = struct.unpack(f'<{n // 4}I', x); wy = struct.unpack(f'<{n // 4}I', y)
    d = sum(1 for p, q in zip(wx, wy) if p != q and mask(p) != mask(q))
    if d: bad.append((i, a[i], d, n))
names = {}
for l in subprocess.run(['nm', sys.argv[3]], capture_output=True, text=True).stdout.splitlines():
    p = l.split()
    if len(p) == 3 and p[1] in 'tT': names.setdefault(int(p[0], 16) - BASE, p[2])
print(len(a) - 1, 'functions;', len(bad), 'differ beyond address fields')
dm = subprocess.run(['xcrun', 'swift-demangle', '--simplified', '--compact'], input='\n'.join(names.get(x[1], '?') for x in bad[:40]), capture_output=True, text=True).stdout.splitlines()
for x, d in zip(bad, dm): print(f'#{x[0]} {x[1]:#x} {x[2]} of {x[3] // 4} words | {d[:120]}')
