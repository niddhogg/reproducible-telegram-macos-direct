#!/usr/bin/env python3
"""All functions whose size differs between two thin binaries (by LC_FUNCTION_STARTS index), named from our unstripped.
usage: fsizediff.py OURS_THIN REF_THIN OURS_UNSTRIPPED"""
import os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from refoff import fstarts, BASE
a = fstarts(sys.argv[1]); b = fstarts(sys.argv[2])
print('function counts', len(a), len(b))
names = {}
for l in subprocess.run(['nm', sys.argv[3]], capture_output=True, text=True).stdout.splitlines():
    p = l.split()
    if len(p) == 3 and p[1] in 'tT': names.setdefault(int(p[0], 16) - BASE, p[2])
out = [(i, a[i], a[i + 1] - a[i], b[i + 1] - b[i], names.get(a[i], '?')) for i in range(min(len(a), len(b)) - 1) if a[i + 1] - a[i] != b[i + 1] - b[i]]
print(len(out), 'functions differ in size')
dm = subprocess.run(['xcrun', 'swift-demangle', '--simplified', '--compact'], input='\n'.join(o[4] for o in out[:60]), capture_output=True, text=True).stdout.splitlines()
for o, d in zip(out, dm): print(f'#{o[0]} {o[1]:#x} ours {o[2]:#x} theirs {o[3]:#x} | {d[:110]}')
