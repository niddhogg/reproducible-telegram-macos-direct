"""step() of ChatNeuralActivityView: compare compiled variants with the direct binary instruction by instruction (addresses and
unrelocated page offsets normalized). usage: stepcmp.py [VARIANT.o]   (no argument: rank dec-stable/lottery variants;
with one: print where it differs). Reads cmp/Telegram-direct-arm64 (thin arm64 slice of the direct download).
The function sits at 0x102024d78 (0x5720 bytes) in that binary."""
import collections, difflib, re, subprocess, sys, glob
SYM = '_$s16NeuralActivityUI04ChatA5CloudV4step2to4sizeySd_So6CGSizeVtF'
def norm(lines):
    out = []
    for l in lines:
        p = l.split('\t')
        if len(p) < 2: continue
        ins = '\t'.join(p[1:]).strip()
        ins = re.sub(r'0x[0-9a-f]+', 'X', ins); ins = re.sub(r'#-?\d+', '#N', ins); ins = re.sub(r'<[^>]*>', '', ins); ins = re.sub(r', #X\]', ']', ins)
        out.append(ins)
    return out
def dis_bin(path, start, size):
    r = subprocess.run(['xcrun', 'llvm-objdump', '-d', '--no-show-raw-insn', f'--start-address={start:#x}', f'--stop-address={start+size:#x}', path], capture_output=True, text=True).stdout
    return norm([l for l in r.splitlines() if re.match(r'^\s*[0-9a-f]+:', l)])
def dis_obj(path):
    r = subprocess.run(['xcrun', 'llvm-objdump', '-d', '--no-show-raw-insn', f'--disassemble-symbols={SYM}', path], capture_output=True, text=True).stdout
    return norm([l for l in r.splitlines() if re.match(r'^\s*[0-9a-f]+:', l)])
ref = dis_bin('cmp/Telegram-direct-arm64', 0x102024d78, 0x5720)
print('direct', len(ref), 'instructions')
rc = collections.Counter(i.split()[0] for i in ref)
res = []
for o in ([] if len(sys.argv) > 1 else sorted(glob.glob('dec-stable/lottery/ChatNeuralActivityView.*.o'))[:60]):
    v = dis_obj(o)
    sm = difflib.SequenceMatcher(None, ref, v, autojunk=False)
    vc = collections.Counter(i.split()[0] for i in v)
    multiset_same = collections.Counter(ref) == collections.Counter(v)
    res.append((sm.ratio(), len(v), o.split('.')[-2], multiset_same, sum(((rc - vc) + (vc - rc)).values())))
res.sort(reverse=True)
for r in res[:8 if res else 0]: print(f'ratio {r[0]:.4f} len {r[1]} {r[2]} same-instruction-multiset {r[3]} mnemonic-count-diff {r[4]}')
print('any with the same multiset:', sum(1 for r in res if r[3]), 'of', len(res))
if len(sys.argv) > 1:
    v = dis_obj(sys.argv[1]); sm = difflib.SequenceMatcher(None, ref, v, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != 'equal': print(tag, f'direct[{i1}:{i2}]', ref[i1:i2][:6], f'ours[{j1}:{j2}]', v[j1:j2][:6])
