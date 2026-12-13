#!/usr/bin/env python3
"""Function-level comparison of two thin arm64 Mach-O files (store vs ours), robust to layout shifts.
Each function (LC_FUNCTION_STARTS) is normalized: the address parts of BL/B, ADRP/ADR and of ADD/LDR/STR that use an
ADRP-loaded base are masked. Functions are matched by normalized hash (a multiset).
usage: funcdiff.py THEIRS OURS [OURS_DSYM_DWARF] [--list N]"""
import hashlib, struct, subprocess, sys
from collections import Counter, defaultdict

def uleb(b, i):
    r = s = 0
    while True:
        x = b[i]; i += 1; r |= (x & 0x7f) << s; s += 7
        if x < 0x80: return r, i

def parse(path):
    d = open(path, 'rb').read()
    ncmds = struct.unpack_from('<I', d, 16)[0]; off = 32; text = None; fs = None; base = 0
    for _ in range(ncmds):
        cmd, size = struct.unpack_from('<II', d, off)
        if cmd == 0x19:
            seg = d[off + 8:off + 24].rstrip(b'\0')
            vmaddr, vmsize, fileoff = struct.unpack_from('<QQQ', d, off + 24)
            if seg == b'__TEXT': base = vmaddr - fileoff
            for i in range(struct.unpack_from('<I', d, off + 64)[0]):
                so = off + 72 + i * 80
                if d[so:so + 16].rstrip(b'\0') == b'__text':
                    addr, sz, foff = struct.unpack_from('<QQI', d, so + 32); text = (addr, sz, foff)
        if cmd == 0x26:
            fs = struct.unpack_from('<II', d, off + 8)
        off += size
    starts = []; a = base; i, end = fs[0], fs[0] + fs[1]
    while i < end:
        v, i = uleb(d, i)
        if v == 0: break
        a += v; starts.append(a)
    taddr, tsz, tfoff = text
    starts = [s for s in starts if taddr <= s < taddr + tsz]
    funcs = []
    for k, s in enumerate(starts):
        e = starts[k + 1] if k + 1 < len(starts) else taddr + tsz
        funcs.append((s, d[tfoff + (s - taddr): tfoff + (e - taddr)]))
    return funcs

def norm(code):
    return hashlib.sha1(struct.pack('<%dI' % len(nw := norm_words(code)), *nw)).hexdigest()

def norm_words(code):
    w = list(struct.unpack('<%dI' % (len(code) // 4), code[:len(code) // 4 * 4]))
    adrp_regs = set()
    NOP, REF = 0xd503201f, 0x91000000          # canonical «page address» and «address/value reached from a page»
    for k, x in enumerate(w):
        if (x & 0x7c000000) == 0x14000000: w[k] = x & 0xfc000000; continue           # B / BL imm26
        if (x & 0x9f000000) == 0x90000000:                                           # ADRP (the linker may make it a NOP)
            adrp_regs.add(x & 31); w[k] = NOP if CANON else x & 0x9f00001f; continue
        if (x & 0x9f000000) == 0x10000000:                                           # ADR (linker: ADRP+ADD → NOP+ADR)
            w[k] = (REF | (x & 31)) if CANON else x & 0x9f00001f; continue
        if (x & 0xff000000) == 0x58000000 or (x & 0xff000000) == 0x18000000 or (x & 0xff000000) == 0x98000000 \
           or (x & 0x3f000000) == 0x1c000000:                                        # LDR literal (linker: ADRP+LDR → NOP+LDR)
            w[k] = (REF | (x & 31)) if CANON else x & 0xff00001f; continue
        rn = (x >> 5) & 31
        if CANON and rn in adrp_regs:
            if (x & 0x7f800000) == 0x11000000 or (x & 0x3b400000) == 0x39400000:    # ADD imm / any LDR uimm from a page
                w[k] = REF | (x & 31); continue                                      # (GOT load ↔ ADD after relaxation)
        loose = LOOSE and rn not in (31,)                                            # not sp-relative
        if (x & 0x7f800000) == 0x11000000 and (rn in adrp_regs or loose): w[k] = x & 0xffc003ff; continue  # ADD imm
        if (x & 0x3b000000) == 0x39000000 and (rn in adrp_regs or loose): w[k] = x & 0xffc003ff; continue  # LDR/STR uimm
    return w

import os
LOOSE = os.environ.get('FUNCDIFF_LOOSE') == '1'   # mask every ADD-imm / LDR/STR-uimm offset (data addresses reached
                                                   # through registers we can't track); control flow stays exact
CANON = os.environ.get('FUNCDIFF_CANON', '1') == '1'  # fold the linker's ADRP/ADD/LDR/ADR/NOP relaxations together

def symbols(dwarf, arch='arm64'):
    out = subprocess.run(['nm', '-arch', arch, '-n', '--defined-only', dwarf], capture_output=True, text=True).stdout
    m = {}
    for l in out.splitlines():
        p = l.split(None, 2)
        if len(p) == 3 and p[1].lower() == 't': m[int(p[0], 16)] = p[2]
    return m

def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    nlist = int(next((a.split('=')[1] for a in sys.argv if a.startswith('--list=')), 40))
    T, O = parse(args[0]), parse(args[1])
    th, oh = Counter(norm(c) for _, c in T), Counter(norm(c) for _, c in O)
    matched = sum(min(th[h], oh[h]) for h in th)
    tb = sum(len(c) for _, c in T); ob = sum(len(c) for _, c in O)
    left_t = th - oh; left_o = oh - th
    tbytes = {}; obytes = {}
    for _, c in T: tbytes[norm(c)] = len(c)
    print(f'store: {len(T)} functions, {tb} bytes; ours: {len(O)} functions, {ob} bytes')
    print(f'matched functions: {matched} ({100.0 * matched / len(T):.2f}% of store)')
    print(f'store-only: {sum(left_t.values())} functions, {sum(tbytes[h] * n for h, n in left_t.items())} bytes')
    print(f'ours-only:  {sum(left_o.values())} functions')
    if len(args) > 2:
        sym = symbols(args[2]); names = Counter(); seen = defaultdict(int)
        rows = []
        for a, c in O:
            h = norm(c)
            if left_o[h] > seen[h]:
                seen[h] += 1
                n = sym.get(a, f'?{a:#x}')
                rows.append((len(c), n))
        rows.sort(reverse=True)
        dm = subprocess.run(['xcrun', 'swift-demangle', '--simplified'], input='\n'.join(n.lstrip('_') if n.startswith('_$s') else n for _, n in rows),
                            capture_output=True, text=True).stdout.splitlines()
        print(f'ours-only functions, biggest first (of {len(rows)}):')
        for (size, n), d in list(zip(rows, dm))[:nlist]:
            print(f'  {size:7d}  {d[:170]}')
        open(args[1] + '.ours-only.txt', 'w').write('\n'.join(f'{s}\t{d}' for (s, n), d in zip(rows, dm)))

if __name__ == '__main__':
    main()
