#!/usr/bin/env python3
"""Compare a Mac App Store app with our build, file by file.
Mach-O: per architecture, everything before the code signature must be identical, except the signature's own size
fields (LC_CODE_SIGNATURE datasize, __LINKEDIT sizes), which Apple's re-signing changes. Differences are located by
segment/section. Other files: sha256; Info.plist: keys.
usage: macdiff.py STORE.app OURS.app"""
import hashlib, os, plistlib, struct, sys
from collections import Counter

def files(root):
    out = {}
    for d, dirs, fs in os.walk(root):
        for f in fs + [x for x in dirs if os.path.islink(os.path.join(d, x))]:
            p = os.path.join(d, f)
            out[os.path.relpath(p, root)] = p
    return out

def slices(data):
    magic = struct.unpack_from('>I', data)[0]
    if magic in (0xcafebabe, 0xcafebabf):
        n = struct.unpack_from('>I', data, 4)[0]; r = {}
        for i in range(n):
            if magic == 0xcafebabe:
                ct, st, off, size, al = struct.unpack_from('>iiIII', data, 8 + i * 20)
            else:
                ct, st, off, size, al = struct.unpack_from('>iiQQI', data, 8 + i * 32)
            r[{0x1000007: 'x86_64', 0x100000c: 'arm64'}.get(ct, hex(ct))] = data[off:off + size]
        return r
    if struct.unpack_from('<I', data)[0] == 0xfeedfacf:
        ct = struct.unpack_from('<i', data, 4)[0]
        return {{0x1000007: 'x86_64', 0x100000c: 'arm64'}.get(ct, hex(ct)): data}
    return None

def layout(s):
    """normalized bytes before the signature, and a list of (start, end, name) ranges"""
    ncmds, sizeofcmds = struct.unpack_from('<II', s, 16)
    b = bytearray(s); off = 32; sig = len(s); ranges = []
    for _ in range(ncmds):
        cmd, size = struct.unpack_from('<II', s, off)
        if cmd == 0x1d:                                   # LC_CODE_SIGNATURE
            sig = struct.unpack_from('<I', s, off + 8)[0]
            struct.pack_into('<I', b, off + 12, 0)
        if cmd == 0x19:                                   # LC_SEGMENT_64
            seg = s[off + 8:off + 24].rstrip(b'\0').decode()
            vmaddr, vmsize, fileoff, filesize = struct.unpack_from('<QQQQ', s, off + 24)
            nsects = struct.unpack_from('<I', s, off + 64)[0]
            if seg == '__LINKEDIT':
                struct.pack_into('<Q', b, off + 32, 0); struct.pack_into('<Q', b, off + 48, 0)
            for i in range(nsects):
                so = off + 72 + i * 80
                sect = s[so:so + 16].rstrip(b'\0').decode()
                addr, sz, foff = struct.unpack_from('<QQI', s, so + 32)
                if foff: ranges.append((foff, foff + sz, f'{seg},{sect}'))
            ranges.append((fileoff, fileoff + filesize, seg))
        off += size
    ranges.append((0, 32 + sizeofcmds, 'header+load commands'))
    return bytes(b[:sig]), ranges

def where(pos, ranges):
    best = None
    for a, e, n in ranges:
        if a <= pos < e and (best is None or e - a < best[1] - best[0]): best = (a, e, n)
    return best[2] if best else 'outside segments'

def main(store, ours):
    S, O = files(store), files(ours)
    only_s, only_o = sorted(set(S) - set(O)), sorted(set(O) - set(S))
    same = 0; rows = []
    for rel in sorted(set(S) & set(O)):
        a, b = S[rel], O[rel]
        if os.path.islink(a) or os.path.islink(b):
            if os.readlink(a) != os.readlink(b): rows.append(f'DIFF  {rel}: symlink')
            else: same += 1
            continue
        da, db = open(a, 'rb').read(), open(b, 'rb').read()
        if da == db: same += 1; continue
        if rel.endswith('_CodeSignature/CodeResources'): rows.append(f'skip  {rel}: signature resources'); continue
        sa, sb = (slices(da) if len(da) > 8 else None), (slices(db) if len(db) > 8 else None)
        if sa and sb:
            for arch in sorted(set(sa) | set(sb)):
                if arch not in sa or arch not in sb: rows.append(f'DIFF  {rel} [{arch}]: slice missing'); continue
                na, ra = layout(sa[arch]); nb, rb = layout(sb[arch])
                if na == nb: rows.append(f'CODE= {rel} [{arch}]: identical before the signature ({len(na)} bytes)'); continue
                n = min(len(na), len(nb)); diffs = Counter()
                for c in range(0, n, 4096):
                    if na[c:c + 4096] == nb[c:c + 4096]: continue
                    for i in range(c, min(c + 4096, n)):
                        if na[i] != nb[i]: diffs[where(i, ra)] += 1
                extra = f', sizes {len(na)} vs {len(nb)}' if len(na) != len(nb) else ''
                rows.append(f'DIFF  {rel} [{arch}]: {sum(diffs.values())} bytes differ{extra}: ' +
                            ', '.join(f'{k} {v}' for k, v in diffs.most_common(6)))
            continue
        if rel.endswith('Info.plist'):
            try:
                pa, pb = plistlib.loads(da), plistlib.loads(db)
                keys = sorted(k for k in set(pa) | set(pb) if pa.get(k) != pb.get(k))
                rows.append(f'PLIST {rel}: keys differ {keys}'); continue
            except Exception: pass
        rows.append(f'DIFF  {rel}: {len(da)} vs {len(db)} bytes')
    print(f'files: store {len(S)}, ours {len(O)}; identical {same}')
    for r in only_s: print(f'ONLY-STORE {r}')
    for r in only_o: print(f'ONLY-OURS  {r}')
    for r in rows: print(r)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
