#!/usr/bin/env python3
"""Fast Swift lottery for one function: compile one file many times in parallel (the compiler's output depends on heap
addresses), keep a variant whose function has the target size and whose bytes equal a reference binary's function except
at relocated words (calls, adrp/add/ldr of other symbols).
usage: fastlot.py RUN_SH OUT_DIR SYMBOL TARGET_SIZE REF_THIN REF_FILEOFF N P
  RUN_SH: a shell script compiling the file to "$OUTDIR/out.$1.o" (arg 1 = run number), run from the build tree."""
import shlex, concurrent.futures as cf, collections, os, re, shutil, struct, subprocess, sys, time
run_sh, out, sym, target, ref, refoff, n, par = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4], 16), sys.argv[5], int(sys.argv[6], 16), int(sys.argv[7]), int(sys.argv[8])
os.makedirs(out, exist_ok=True)
REF = open(ref, 'rb').read()
CWD = '/Users/mikerenoir/build-Stable/telegrammacos'
ENV = dict(os.environ, DEVELOPER_DIR='/Applications/Xcode_26.2.app/Contents/Developer', SOURCE_DATE_EPOCH='1796051901', HOME='/Users/mikerenoir')

def text_section(obj):
    d = open(obj, 'rb').read(); ncmds = struct.unpack_from('<I', d, 16)[0]; off = 32
    for _ in range(ncmds):
        cmd, sz = struct.unpack_from('<II', d, off)
        if cmd == 0x19:
            nsects = struct.unpack_from('<I', d, off + 64)[0]
            for i in range(nsects):
                s = off + 72 + i * 80
                if d[s:s+16].rstrip(b'\0') == b'__text':
                    addr, size = struct.unpack_from('<QQ', d, s + 32); fo, align, reloff, nreloc = struct.unpack_from('<IIII', d, s + 48)
                    return d, addr, size, fo, reloff, nreloc
        off += sz
    raise SystemExit('no __text')

def func_range(obj):
    syms = []
    for l in subprocess.run(['nm', '-n', obj], capture_output=True, text=True).stdout.splitlines():
        p = l.split()
        if len(p) == 3 and p[1] in 'tT': syms.append((int(p[0], 16), p[2]))
    for i, (a, s) in enumerate(syms):
        if s == sym:
            return a, (syms[i + 1][0] if i + 1 < len(syms) else None)
    return None, None

def check(obj):
    a, b = func_range(obj)
    if a is None or b is None: return 'nosym', None
    size = b - a
    if size != target: return 'size', size
    d, addr, tsize, fo, reloff, nreloc = text_section(obj)
    masked = set()
    for i in range(nreloc):
        r_addr, info = struct.unpack_from('<iI', d, reloff + i * 8)
        if r_addr >= 0 and not r_addr & 0x80000000: masked.update(range(r_addr, r_addr + 4))   # the 4 bytes a relocation patches
    mine = d[fo + (a - addr): fo + (b - addr)]
    theirs = REF[refoff: refoff + size]
    bad = [k for k in range(size) if mine[k] != theirs[k] and (a - addr + k) not in masked]
    return ('MATCH' if not bad else 'bytes'), (size, len(bad))

def one(k):
    o = os.path.join(out, f'out.{k}.o')
    subprocess.run(['bash', run_sh, str(k)], cwd=CWD, env=ENV, capture_output=True)
    if not os.path.exists(o): return k, 'fail', None
    res, info = check(o)
    # VERIFY (env): a command that must also accept the file (e.g. the whole-file check); else it is only 'partial'
    if res == 'MATCH' and os.environ.get('VERIFY'):
        v = subprocess.run(shlex.split(os.environ['VERIFY']) + [o], capture_output=True, text=True)
        if v.returncode != 0: res = 'partial'; info = (v.stdout.strip().splitlines() or [''])[-1][-160:]
    if res == 'MATCH': shutil.copy(o, os.path.join(out, f'MATCH.{k}.o'))
    elif res == 'partial': shutil.copy(o, os.path.join(out, f'partial.{k}.o'))
    elif res == 'bytes': shutil.copy(o, os.path.join(out, f'sizeok.{k}.o'))
    os.remove(o)
    return k, res, info

hist = collections.Counter(); t0 = time.time(); found = None
with cf.ThreadPoolExecutor(par) as ex:
    futs = [ex.submit(one, k) for k in range(1, n + 1)]
    for i, f in enumerate(cf.as_completed(futs), 1):
        k, res, info = f.result()
        hist[(res, info if res == 'size' else None)] += 1
        if res in ('MATCH', 'bytes', 'partial'): print(f'run {k}: {res} {info}', flush=True)
        if res == 'MATCH' and not found:
            found = k
            ex.shutdown(wait=False, cancel_futures=True)
            break
        if i % 50 == 0: print(f'{i}/{n} done, {time.time()-t0:.0f}s, matches so far: {found}', flush=True)
        if i % 500 == 0: print('hist at', i, sorted((hex(x[1]), c) for x, c in hist.items() if x[0] == 'size' and x[1]), flush=True)
print('sizes seen:', sorted(((hex(x[1]) if x[1] else x[0]), c) for x, c in hist.items())[:40])
print('FOUND' if found else 'NOT FOUND', found)
