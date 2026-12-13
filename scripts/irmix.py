#!/usr/bin/env python3
"""IR tools for the step() search (LLVM gave the same object from the same IR in 6 of 6 runs, so the IR decides the code).
  irmix.py strip IN.ll OUT.ll                  drop debug info (does not change code; checked on step)
  irmix.py mix BASE.ll OUT.ll NAME=DONOR.ll ... take function NAME's body from DONOR into BASE (both stripped first),
                                               with the non-debug metadata it references appended under new ids
  irmix.py mixdbg BASE.ll OUT.ll NAME=DONOR.ll  the same with debug info kept: each metadata node the donor body uses is
                                               mapped to the base node with the same structure (iterated hashing over
                                               references), or appended under a new id. Debug info decides which
                                               functions get unwind entries, so a stripped mix links differently."""
import re, sys

MD_DEF = re.compile(r'^!(\d+) = (.*)$', re.M)


def strip(t):
    out = []
    for l in t.split('\n'):
        s = l.lstrip()
        if s.startswith('#dbg_') or s.startswith('call void @llvm.dbg.'): continue
        if l.startswith('!llvm.dbg.cu'): continue
        l = re.sub(r', !dbg !\d+', '', l)
        if l.startswith('define '): l = re.sub(r' !dbg !\d+', '', l)
        out.append(l)
    t = '\n'.join(out)
    # module flags that announce debug info
    flags = re.search(r'^!llvm\.module\.flags = !\{(.*)\}$', t, re.M)
    if flags:
        md = dict(MD_DEF.findall(t))
        keep = [x for x in re.findall(r'!\d+', flags.group(1)) if 'Debug Info Version' not in md.get(x[1:], '') and 'Dwarf Version' not in md.get(x[1:], '')]
        t = t[:flags.start()] + '!llvm.module.flags = !{' + ', '.join(keep) + '}' + t[flags.end():]
    return t


def body_span(t, name):
    i = t.find('@"' + name + '"(')
    if i < 0: i = t.find('@' + name + '(')
    s = t.rfind('\ndefine ', 0, i) + 1; e = t.find('\n}\n', i) + 3
    return s, e


def mix(base, donors):
    md_base = dict(MD_DEF.findall(base)); nxt = max(int(k) for k in md_base) + 1 if md_base else 0
    appended = []
    for name, donor in donors:
        md = dict(MD_DEF.findall(donor)); remap = {}

        def take(k):
            nonlocal nxt
            if k in remap: return remap[k]
            remap[k] = str(nxt); nxt += 1
            text = re.sub(r'!(\d+)', lambda m: '!' + take(m.group(1)), md[k])
            appended.append(f'!{remap[k]} = {text}')
            return remap[k]
        s, e = body_span(donor, name); body = donor[s:e]
        body = re.sub(r'!(\d+)', lambda m: '!' + take(m.group(1)) if m.group(1) in md else m.group(0), body)
        bs, be = body_span(base, name)
        base = base[:bs] + body + base[be:]
    return base.rstrip('\n') + '\n' + '\n'.join(appended) + '\n'


def structure(md, rounds=8):
    """{id: hash}: Weisfeiler-Lehman style hashing of metadata nodes, references replaced by the referee's hash."""
    import hashlib
    cu = {k for k, v in md.items() if 'DICompileUnit(' in v}     # one per file: the same unit in both files
    h = {k: 'CU' if k in cu else hashlib.sha1(re.sub(r'!\d+', '!', v).encode()).hexdigest() for k, v in md.items()}
    for _ in range(rounds):
        h = {k: 'CU' if k in cu else hashlib.sha1(re.sub(r'!(\d+)', lambda m: '!' + h.get(m.group(1), m.group(1)), v).encode()).hexdigest()
             for k, v in md.items()}
    return h


def mixdbg(base, donors):
    md_base = dict(MD_DEF.findall(base)); hb = structure(md_base)
    by_hash = {}
    for k, v in hb.items(): by_hash.setdefault(v, k)
    nxt = max(int(k) for k in md_base) + 1; appended = []; stats = {'mapped': 0, 'appended': 0}
    for name, donor in donors:
        md = dict(MD_DEF.findall(donor)); hd = structure(md); remap = {}

        def take(k):
            nonlocal nxt
            if k in remap: return remap[k]
            if hd[k] in by_hash:
                remap[k] = by_hash[hd[k]]; stats['mapped'] += 1; return remap[k]
            remap[k] = str(nxt); nxt += 1; stats['appended'] += 1
            text = re.sub(r'!(\d+)', lambda m: '!' + take(m.group(1)) if m.group(1) in md else m.group(0), md[k])
            appended.append(f'!{remap[k]} = {text}')
            return remap[k]
        s_, e_ = body_span(donor, name); body = donor[s_:e_]
        body = re.sub(r'!(\d+)', lambda m: '!' + take(m.group(1)) if m.group(1) in md else m.group(0), body)
        bs, be = body_span(base, name)
        base = base[:bs] + body + base[be:]
    sys.stderr.write(f'metadata: {stats}\n')
    return base.rstrip('\n') + '\n' + '\n'.join(appended) + '\n'


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'strip':
        open(sys.argv[3], 'w').write(strip(open(sys.argv[2]).read()))
    elif cmd == 'mix':
        base = strip(open(sys.argv[2]).read())
        donors = []
        for a in sys.argv[4:]:
            n, p = a.split('=', 1); donors.append((n, strip(open(p).read())))
        open(sys.argv[3], 'w').write(mix(base, donors))
    elif cmd == 'mixdbg':
        donors = []
        for a in sys.argv[4:]:
            n, p = a.split('=', 1); donors.append((n, open(p).read()))
        open(sys.argv[3], 'w').write(mixdbg(open(sys.argv[2]).read(), donors))
