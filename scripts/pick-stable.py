#!/usr/bin/env python3
"""Pick, among compiled variants of one source file, the one whose code equals the reference binary's (relocated words
masked). Which functions the linker kept from that file, and where, comes from our link map (ld -map); a function's place
and size in the reference come from its index in LC_FUNCTION_STARTS (refoff.py: same function count in both).
usage: pick-stable.py REF_THIN OURS_UNSTRIPPED_THIN LINK_MAP MODULE_OBJECT FILE_OBJECT CANDIDATE.o...
  MODULE_OBJECT = the object path as the map lists it (a prelinked module, ld -r of all its files);
  FILE_OBJECT = the one file's object that went into it. Inside the module the file's functions are one run: from its
  first function whose name is unique in the module, onward while names belong to the file.
  -v (first arg) prints, for each candidate, the first difference.  Prints MATCH <file> for the first full match."""
import os, re, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from refoff import RefMap, BASE

args = sys.argv[1:]; verbose = args[0] == '-v'
if verbose: args = args[1:]
ref_path, ours, mapfile, linked, fileobj, cands = args[0], args[1], args[2], args[3], args[4], args[5:]
ref = open(ref_path, 'rb').read(); rm = RefMap(ours, ref_path)


def kept_functions(mapfile, linked):
    """[(our address, atom size, name)] for the linked object's atoms in __TEXT,__text, in address order."""
    idx = None; text = None; out = []; part = None
    with open(mapfile, errors='replace') as f:
        for line in f:
            if line.startswith('# Object files:'): part = 'obj'; continue
            if line.startswith('# Sections:'): part = 'sec'; continue
            if line.startswith('# Symbols:'): part = 'sym'; continue
            if line.startswith('# Dead Stripped Symbols:'): break
            if line.startswith('#'): continue
            if part == 'obj':
                m = re.match(r'\[\s*(\d+)\] (.*)$', line.rstrip('\n'))
                if m and m.group(2) == linked: idx = int(m.group(1))
            elif part == 'sec':
                p = line.split()
                if len(p) >= 4 and p[2] == '__TEXT' and p[3] == '__text': text = (int(p[0], 16), int(p[0], 16) + int(p[1], 16))
            elif part == 'sym':
                m = re.match(r'(0x[0-9A-Fa-f]+)\s+(0x[0-9A-Fa-f]+)\s+\[\s*(\d+)\]\s(.*)$', line.rstrip('\n'))
                if m and int(m.group(3)) == idx:
                    a = int(m.group(1), 16)
                    if text[0] <= a < text[1]: out.append((a - BASE, int(m.group(2), 16), m.group(4)))
    if idx is None: sys.exit(f'{linked} is not in {mapfile}')
    return sorted(out)


def text(obj):
    d = open(obj, 'rb').read(); ncmds = struct.unpack_from('<I', d, 16)[0]; off = 32
    for _ in range(ncmds):
        cmd, sz = struct.unpack_from('<II', d, off)
        if cmd == 0x19:
            for i in range(struct.unpack_from('<I', d, off + 64)[0]):
                s = off + 72 + i * 80
                if d[s:s + 16].rstrip(b'\0') == b'__text':
                    a, size = struct.unpack_from('<QQ', d, s + 32); fo, _, reloff, nreloc = struct.unpack_from('<IIII', d, s + 48)
                    masked = set()
                    for k in range(nreloc):
                        r, info = struct.unpack_from('<iI', d, reloff + k * 8)
                        if r >= 0: masked.update(range(r, r + 4))
                    return d, a, size, fo, masked
        off += sz


def textsyms(path):
    """{name: address} of the non-weak text symbols (weak copies may be coalesced to another file's)."""
    out = {}
    for l in subprocess.run(['nm', '-m', path], capture_output=True, text=True).stdout.splitlines():
        if '(__TEXT,__text)' not in l or 'weak' in l: continue
        p = l.split(); out[p[-1]] = int(p[0], 16)
    return out


def own_sizes(path):
    d, ta, tsize, fo, masked = text(path); syms = textsyms(path)
    allsyms = set()
    for l in subprocess.run(['nm', path], capture_output=True, text=True).stdout.splitlines():
        p = l.split()
        if len(p) == 3 and p[1] in 'tT': allsyms.add(int(p[0], 16))
    addrs = sorted(allsyms) + [ta + tsize]
    return {n: (a, addrs[addrs.index(a) + 1] - a) for n, a in syms.items()}, (d, ta, fo, masked)


# Place the file's functions in our binary by content: our binary was linked from FILE_OBJECT, so each kept function
# is the map atom of the module with its name and size whose bytes equal the file's (relocated words masked).
kept = kept_functions(mapfile, linked)
byname = {}
for a, asz, n in kept: byname.setdefault(n, []).append((a, asz))
ours_bytes = open(os.environ.get('OURS_THIN', ours), 'rb').read()
fsz, (fdat, fta, ffo, fmask) = own_sizes(fileobj)
starts = set(rm.a); want = {}; ambiguous = 0
for n, (fa, fk) in fsz.items():
    hits = []
    for a, asz in byname.get(n, ()):
        k = min(asz, fk)
        if all(fdat[ffo + fa - fta + i] == ours_bytes[a + i] or (fa - fta + i) in fmask for i in range(k)): hits.append((a, asz))
    if not hits:
        if os.environ.get('DEBUG') == '2': print('unplaced', n, 'in map' if n in byname else 'not in map', file=sys.stderr)
        continue  # dead-stripped
    if len(hits) > 1: ambiguous += 1
    a, asz = hits[0]
    if a not in starts: continue
    o, rs, us = rm.where_addr(a); want[n] = (o, rs, us, asz, fk)
l_out = [n for n in sorted(fsz, key=lambda n: fsz[n][0]) if n.startswith('_OUTLINED_FUNCTION_')]
l_pos = set(l_out)
if os.environ.get('DEBUG'): print(f'{len(want)} functions placed, {ambiguous} with identical twins', file=sys.stderr)


def check(obj):
    d, ta, tsize, fo, masked = text(obj)
    syms = {}
    for l in subprocess.run(['nm', obj], capture_output=True, text=True).stdout.splitlines():
        p = l.split()
        if len(p) == 3 and p[1] in 'tT': syms[p[2]] = int(p[0], 16)
    addrs = sorted(set(syms.values())) + [ta + tsize]
    # _OUTLINED_FUNCTION_n numbers differ between variants of one file: match those by their order in the file
    c_out = [n for n in sorted(syms, key=syms.get) if n.startswith('_OUTLINED_FUNCTION_')]
    if len(c_out) != len(l_out) and not os.environ.get('SKIP_OUTLINED'): return f'{len(c_out)} outlined functions, linked file has {len(l_out)}'
    for n, (o, rs, us, asz, kl) in sorted(want.items(), key=lambda x: x[1][0]):
        if n in l_pos and os.environ.get('SKIP_OUTLINED'): continue  # the linker folds identical ones: check by relink
        cn = c_out[l_out.index(n)] if n in l_pos else n
        if cn not in syms: return f'{n}: not in this variant'
        a = syms[cn]; b = addrs[addrs.index(a) + 1]; kc = b - a
        # sizes relative to what is linked in ours, so label and padding quirks cancel: the reference must differ from
        # ours by exactly as much as this variant differs from the linked file
        if rs - us != kc - kl: return f'{n}: size {kc:#x} (linked {kl:#x}), reference {rs:#x} (ours {us:#x})'
        k = min(kc, asz + kc - kl)
        mine = d[fo + a - ta: fo + a - ta + k]; theirs = ref[o:o + k]
        bad = sum(1 for i in range(k) if mine[i] != theirs[i] and (a - ta + i) not in masked)
        if bad: return f'{n}: {bad} bytes differ (size {k:#x})'
    return None


if os.environ.get('DEBUG') == '3':  # outlined functions: object order vs place in ours, sizes (linked, ours, reference)
    rows = [(fsz[n][0], n) for n in l_out]
    for fa, n in rows:
        w = want.get(n); print(f'{n:26} obj {fa:#7x} ' + (f'ours {w[0]:#x} kl {w[4]:#x} us {w[2]:#x} rs {w[1]:#x}' if w else 'not placed'))
    for c in cands:
        d, ta, tsize, fo, masked = text(c); sy = {}
        for l in subprocess.run(['nm', c], capture_output=True, text=True).stdout.splitlines():
            p = l.split()
            if len(p) == 3 and p[1] in 'tT': sy[p[2]] = int(p[0], 16)
        ad = sorted(set(sy.values())) + [ta + tsize]
        print(c.split('/')[-1], ' '.join(f'{ad[ad.index(sy[n]) + 1] - sy[n]:#x}' for n in sorted(sy, key=sy.get) if n.startswith('_OUTLINED_FUNCTION_')))
    sys.exit(0)

why = None
for c in cands:
    why = check(c)
    if verbose: print(c, why or 'MATCH')
    if why is None: print('MATCH', c, f'({len(want)} functions)'); sys.exit(0)
print('NONE', len(cands), 'checked; last:', why)
sys.exit(1)
