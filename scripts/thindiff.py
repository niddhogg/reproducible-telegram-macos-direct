#!/usr/bin/env python3
"""Byte compare of two thin Mach-O slices before the code signature (macdiff rules), per section. usage: thindiff.py STORE OURS"""
import sys
from collections import Counter
from macdiff import layout, where
a, b = open(sys.argv[1], 'rb').read(), open(sys.argv[2], 'rb').read()
na, ra = layout(a); nb, rb = layout(b)
if na == nb: print(f'identical before the signature ({len(na)} bytes)'); sys.exit(0)
n = min(len(na), len(nb)); diffs = Counter(); first = {}
for c in range(0, n, 4096):
    if na[c:c + 4096] == nb[c:c + 4096]: continue
    for i in range(c, min(c + 4096, n)):
        if na[i] != nb[i]:
            w = where(i, ra); diffs[w] += 1; first.setdefault(w, i)
print(f'{sum(diffs.values())} bytes differ, sizes {len(na)} vs {len(nb)}')
for k, v in diffs.most_common(20): print(f'  {k}: {v} (first at file offset {first[k]:#x})')
