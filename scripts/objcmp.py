#!/usr/bin/env python3
"""Fast loop: functions of one compiled object file (.o, arm64) vs the store binary, by normalized code.
usage: objcmp.py STORE_THIN OBJ.o [--all]     (lists each function of OBJ.o: = matched / ✗ not in store)"""
import os, struct, subprocess, sys
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import funcdiff  # noqa
funcdiff.LOOSE = True
from funcdiff import parse, norm  # noqa

def obj_functions(path):
    d = open(path, 'rb').read()
    ncmds = struct.unpack_from('<I', d, 16)[0]; off = 32; text = None; symoff = None
    sect_index = 0; text_index = None
    for _ in range(ncmds):
        cmd, size = struct.unpack_from('<II', d, off)
        if cmd == 0x19:
            for i in range(struct.unpack_from('<I', d, off + 64)[0]):
                so = off + 72 + i * 80; sect_index += 1
                if d[so:so + 16].rstrip(b'\0') == b'__text' and d[so + 16:so + 32].rstrip(b'\0') == b'__TEXT':
                    addr, sz, foff = struct.unpack_from('<QQI', d, so + 32); text = (addr, sz, foff); text_index = sect_index
        if cmd == 0x2:
            symoff, nsyms, stroff, strsize = struct.unpack_from('<IIII', d, off + 8)
        off += size
    syms = []
    for k in range(nsyms):
        n_strx, n_type, n_sect, n_desc, n_value = struct.unpack_from('<IBBHQ', d, symoff + k * 16)
        if n_type & 0xe0: continue
        if (n_type & 0x0e) == 0x0e and n_sect == text_index:
            e = d.index(b'\0', stroff + n_strx); name = d[stroff + n_strx:e].decode()
            if name.startswith('ltmp') or name.startswith('l_'): continue
            syms.append((n_value, name))
    syms.sort()
    addr, sz, foff = text
    out = []
    for k, (v, n) in enumerate(syms):
        e = syms[k + 1][0] if k + 1 < len(syms) else addr + sz
        if e > v: out.append((n, d[foff + v - addr: foff + e - addr]))
    return out

if __name__ == '__main__':
    store = Counter(norm(c) for _, c in parse(sys.argv[1]))
    fs = obj_functions(sys.argv[2])
    dm = subprocess.run(['xcrun', 'swift-demangle', '--simplified'], input='\n'.join(n[1:] if n.startswith('_$s') else n for n, _ in fs),
                        capture_output=True, text=True).stdout.splitlines()
    ok = 0
    for (n, c), d in zip(fs, dm):
        hit = store[norm(c)] > 0
        ok += hit
        if not hit or '--all' in sys.argv:
            print(f'{"=" if hit else "✗"} {len(c):6d}  {d[:150]}')
    print(f'{ok}/{len(fs)} functions of {os.path.basename(sys.argv[2])} are in the store binary')
