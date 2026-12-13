#!/usr/bin/env python3
"""Size histogram of one function across object variants (size = next higher text symbol address, or __text end).
usage: fsize.py SYMBOL OBJ...   (-v prints each file's size)"""
import collections, struct, subprocess, sys


def text_end(obj):
    d = open(obj, 'rb').read(); ncmds = struct.unpack_from('<I', d, 16)[0]; off = 32
    for _ in range(ncmds):
        cmd, sz = struct.unpack_from('<II', d, off)
        if cmd == 0x19:
            for i in range(struct.unpack_from('<I', d, off + 64)[0]):
                s = off + 72 + i * 80
                if d[s:s + 16].rstrip(b'\0') == b'__text':
                    a, size = struct.unpack_from('<QQ', d, s + 32); return a + size
        off += sz


def fsize(obj, sym):
    addrs = set(); mine = None
    for l in subprocess.run(['nm', obj], capture_output=True, text=True).stdout.splitlines():
        p = l.split()
        if len(p) == 3 and p[1] in 'tT':
            addrs.add(int(p[0], 16))
            if p[2] == sym: mine = int(p[0], 16)
    if mine is None: return None
    later = [a for a in addrs if a > mine]
    return (min(later) if later else text_end(obj)) - mine


if __name__ == '__main__':
    args = sys.argv[1:]; verbose = args[0] == '-v'
    if verbose: args = args[1:]
    sym, objs = args[0], args[1:]; h = collections.Counter()
    for o in objs:
        s = fsize(o, sym); h[s] += 1
        if verbose: print(o, hex(s) if s is not None else None)
    print(' '.join(f'{hex(k) if k is not None else None}:{v}' for k, v in sorted(h.items(), key=lambda x: (x[0] is None, x[0] or 0))))
