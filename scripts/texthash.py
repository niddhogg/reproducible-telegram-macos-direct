#!/usr/bin/env python3
"""md5 (first 12 hex digits) of an object's code and data sections, as they reach the linked binary.

Left out: debug info (__DWARF) and __LLVM,__swift_modhash, a hash of the compiler's intermediate code that includes the
object's output path (so it differs for every output file) and that the linker drops. Build paths inside the code still
count, so hashes agree only for builds in the same paths as Telegram's CI.

usage: texthash.py OBJ.o...                 print the hash of each object
       texthash.py --list [ROOT]            hash every compiled object of the archive (ROOT: the archive intermediates)
       texthash.py --check REFERENCE [ROOT] print the objects whose hash is not the one in REFERENCE (a --list output)
"""
import hashlib, os, struct, sys

AI = ('/Users/mikerenoir/Library/Caches/TelegramCI/Stable/DerivedData/Build/Intermediates.noindex/'
      'ArchiveIntermediates/Release/IntermediateBuildFilesPath')


def texthash(p):
    d = open(p, 'rb').read()
    if d[:4] != b'\xcf\xfa\xed\xfe':
        return 'not-macho64'
    ncmds = struct.unpack_from('<I', d, 16)[0]; off = 32; h = hashlib.md5()
    for _ in range(ncmds):
        cmd, size = struct.unpack_from('<II', d, off)
        if cmd == 0x19:
            for i in range(struct.unpack_from('<I', d, off + 64)[0]):
                so = off + 72 + i * 80; seg = d[so + 16:so + 32].rstrip(b'\0')
                if seg == b'__DWARF' or d[so:so + 16].rstrip(b'\0') == b'__swift_modhash': continue
                addr, sz, foff, align, reloff, nreloc = struct.unpack_from('<QQIIII', d, so + 32)
                h.update(d[so:so + 32]); h.update(d[foff:foff + sz] if foff else b''); h.update(d[reloff:reloff + 8 * nreloc])
        off += size
    return h.hexdigest()[:12]


def objects(root):
    """Every per-file object of the archive (Objects-normal/<arch>/*.o), not the prelinked ones (Binary/)."""
    for top, dirs, files in os.walk(root):
        if '/Objects-normal/' not in top + '/' or top.endswith('/Binary'): continue
        for f in files:
            if f.endswith('.o'): yield os.path.relpath(os.path.join(top, f), root)


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['--list']:
        root = a[1] if len(a) > 1 else AI
        for rel in sorted(objects(root)): print(f'{texthash(os.path.join(root, rel))}  {rel}')
    elif a[:1] == ['--check']:
        ref = dict(reversed(line.rstrip('\n').split('  ', 1)) for line in open(a[1]) if line.strip())
        root = a[2] if len(a) > 2 else AI
        ours = set(objects(root)); bad = 0
        for rel in sorted(set(ref) | ours):
            if rel not in ours: print(f'missing  {rel}'); bad += 1; continue
            if rel not in ref: print(f'extra    {rel}'); bad += 1; continue
            h = texthash(os.path.join(root, rel))
            if h != ref[rel]: print(f'differs  {rel}  ours {h}  reference {ref[rel]}'); bad += 1
        print(f'{len(ref)} objects in the reference, {bad} not equal', file=sys.stderr)
        sys.exit(1 if bad else 0)
    else:
        for p in a: print(texthash(p), p)
