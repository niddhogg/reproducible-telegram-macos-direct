#!/usr/bin/env python3
"""Where a function of ours sits in the reference binary, by its index in LC_FUNCTION_STARTS (both binaries have the
same number of functions, so index i in ours is index i in theirs even where sizes differ).
usage: refoff.py OURS_UNSTRIPPED_THIN REF_THIN SYMBOL...   prints: symbol ref_fileoff ref_size our_size
As a module: RefMap(ours, ref).where(symbol) -> (ref_fileoff, ref_size, our_size)."""
import bisect, struct, subprocess, sys

BASE = 0x100000000


def fstarts(path):
    d = open(path, 'rb').read(); ncmds = struct.unpack_from('<I', d, 16)[0]; off = 32; text_end = None
    for _ in range(ncmds):
        cmd, sz = struct.unpack_from('<II', d, off)
        if cmd == 0x26: dataoff, datasize = struct.unpack_from('<II', d, off + 8)
        if cmd == 0x19 and d[off + 8:off + 24].rstrip(b'\0') == b'__TEXT':
            for i in range(struct.unpack_from('<I', d, off + 64)[0]):
                s = off + 72 + i * 80
                if d[s:s + 16].rstrip(b'\0') == b'__text':
                    a, size = struct.unpack_from('<QQ', d, s + 32); text_end = a + size - BASE
        off += sz
    blob = d[dataoff:dataoff + datasize]; addr = 0; out = []; i = 0
    while i < len(blob):
        v = 0; sh = 0
        while True:
            b = blob[i]; i += 1; v |= (b & 0x7f) << sh; sh += 7
            if b < 0x80: break
        if v == 0: break
        addr += v; out.append(addr)
    return out + [text_end]


class RefMap:
    def __init__(self, ours, ref):
        self.a = fstarts(ours); self.b = fstarts(ref)
        if len(self.a) != len(self.b): sys.exit(f'function counts differ: {len(self.a)} vs {len(self.b)}')
        self.syms = {}
        for l in subprocess.run(['nm', ours], capture_output=True, text=True).stdout.splitlines():
            p = l.split()
            if len(p) == 3 and p[1] in 'tT': self.syms.setdefault(p[2], []).append(int(p[0], 16) - BASE)
        for v in self.syms.values(): v.sort()

    def unique(self, s):
        return len(self.syms.get(s, ())) == 1

    def addr(self, s, after=0):
        """Our address of s; for a name many objects share (local _OUTLINED_FUNCTION_n), the first one at or after
        `after` (the object's first function), which is this object's own."""
        v = self.syms[s]; k = bisect.bisect_left(v, after)
        if k == len(v): raise KeyError(f'{s} not after {after:#x}')
        return v[k]

    def nearest(self, s, est):
        """Our address of s nearest to an estimate (for local names many objects share)."""
        return min(self.syms[s], key=lambda x: abs(x - est))

    def where_addr(self, a):
        """(ref offset, ref size, our size) of the function that starts at our address a."""
        i = bisect.bisect_left(self.a, a)
        if self.a[i] != a: raise KeyError(f'{a:#x} is not a function start')
        return self.b[i], self.b[i + 1] - self.b[i], self.a[i + 1] - self.a[i]

    def where(self, s, after=0, est=None):
        a = self.nearest(s, est) if est is not None else self.addr(s, after); i = bisect.bisect_left(self.a, a)
        if self.a[i] != a: raise KeyError(f'{s} is not a function start')
        return self.b[i], self.b[i + 1] - self.b[i], self.a[i + 1] - self.a[i]


if __name__ == '__main__':
    m = RefMap(sys.argv[1], sys.argv[2])
    for s in sys.argv[3:]:
        o, rs, us = m.where(s); print(s, hex(o), hex(rs), hex(us))
