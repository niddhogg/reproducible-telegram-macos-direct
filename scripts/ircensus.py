#!/usr/bin/env python3
"""Census of the Swift optimizer's outputs for ChatNeuralActivityView (arm64, direct build): LLVM gave the
same object from the same IR in 6 of 6 runs, so step()'s machine code follows the IR of four functions that vary between runs (step, stepMotes,
collapse, bang). Emit IR (stage-irgen.sh) N times, P at once; for every NEW combination of their IR, generate the object
(stage-codegen.sh), compare step() with the direct build (instruction hunks, sizes) and keep it. Stops on a match.
usage: [CENSUS_DIR=dec-stable/census2] ircensus.py N P [HEAPSHIFT]  -> CENSUS_DIR/{log,combos.json,cg.KEY.o}"""
import concurrent.futures as cf, difflib, hashlib, json, os, re, subprocess, sys, threading, time
here = os.path.dirname(os.path.abspath(__file__)); os.chdir(here); sys.path.insert(0, here)
from fsize import fsize
exec(open(os.path.join(here, 'stepcmp.py')).read().split('ref = dis_bin')[0])
n, par = int(sys.argv[1]), int(sys.argv[2]); shift = len(sys.argv) > 3
KEEP_HUNKS = int(os.environ.get('KEEP_HUNKS', '12'))
SEEDS = [int(x) for x in os.environ.get('SEEDS', '').split(',') if x]   # heap-shift seeds to cycle (default: the run number)
W = os.path.join(here, os.environ.get('CENSUS_DIR', 'dec-stable/census2')); os.makedirs(W, exist_ok=True)
CWD = '/Users/mikerenoir/build-Stable/telegrammacos'
ENV = dict(os.environ, DEVELOPER_DIR='/Applications/Xcode_26.2.app/Contents/Developer', SOURCE_DATE_EPOCH='1796051901', HOME='/Users/mikerenoir')
NAMES = ['$s16NeuralActivityUI04ChatA5CloudV4step2to4sizeySd_So6CGSizeVtF',
         '$s16NeuralActivityUI04ChatA5CloudV9stepMotes33_51D2AABF418F605D6C3BAF342D9432CALL_4time4sizeySf_SdSo6CGSizeVtF',
         '$s16NeuralActivityUI04ChatA5CloudV8collapse33_51D2AABF418F605D6C3BAF342D9432CALL2atySd_tF',
         '$s16NeuralActivityUI04ChatA5CloudV4bang33_51D2AABF418F605D6C3BAF342D9432CALL2at4size4spotySd_So6CGSizeVs5SIMD2VySfGSgtF']
ref = dis_bin('cmp/Telegram-direct-arm64', 0x102024d78, 0x5720)
irgen = open('dec-stable/stage-irgen.sh').read().replace('dec-stable/stage/irgen.$1.ll', os.path.relpath(W, here) + '/ir.$1.ll')
if shift:
    irgen = irgen.replace("/Applications/Xcode_26.2.app/Contents/Developer/Toolchains/XcodeDefault.xctoolchain/usr/bin/swift-frontend ",
                          f"DYLD_INSERT_LIBRARIES={here}/heapshift/heapshift.dylib HEAPSHIFT_SEED=${{SEED:-$1}} /Applications/Xcode_26.2.app/Contents/Developer/Toolchains/XcodeDefault.xctoolchain/usr/bin/swift-frontend ", 1)
if os.environ.get('NOASLR'):   # run the compiler with address randomization off (noaslr/noaslr: posix_spawn flag)
    fe = '/Applications/Xcode_26.2.app/Contents/Developer/Toolchains/XcodeDefault.xctoolchain/usr/bin/swift-frontend '
    i = irgen.index(fe); irgen = irgen[:i] + os.path.join(here, 'noaslr/noaslr') + ' ' + irgen[i:]
open(os.path.join(W, 'irgen.sh'), 'w').write(irgen)


def metadata(t):
    """{id: definition text with nested references blanked}: branch weights (!prof), loop hints and alias scopes steer
    code generation, so a function's identity includes the CONTENT of the metadata it references (debug info excluded)."""
    md = {}
    for m in re.finditer(r'^!(\d+) = (.*)$', t, re.M): md[m.group(1)] = re.sub(r'!\d+', '!N', m.group(2))
    return md


def fid(t, name, md):
    i = t.find('@"' + name + '"(')
    if i < 0: return '-'
    s = t.rfind('\ndefine ', 0, i) + 1; j = t.find('\n}\n', i)
    body = re.sub(r', !dbg !\d+', '', t[s:j + 3])
    body = re.sub(r'!(\d+)', lambda m: '!{' + md.get(m.group(1), '?') + '}', body)
    return hashlib.sha256(body.encode()).hexdigest()[:8]


db_path = os.path.join(W, 'combos.json')
db = json.load(open(db_path)) if os.path.exists(db_path) else {}
lock = threading.Lock(); seen_runs = [0]; found = [None]
log = open(os.path.join(W, 'log'), 'a'); runlog = open(os.path.join(W, 'runs.log'), 'a')


def say(s):
    print(s, flush=True); log.write(s + '\n'); log.flush()


def one(k):
    ll = os.path.join(W, f'ir.{k}.ll')
    seed = SEEDS[k % len(SEEDS)] if SEEDS else k
    subprocess.run(['bash', os.path.join(W, 'irgen.sh'), str(k)], cwd=CWD, env=dict(ENV, SEED=str(seed)), capture_output=True)
    if not os.path.exists(ll): return k, None
    t = open(ll).read(); md = metadata(t); key = '-'.join(fid(t, x, md) for x in NAMES)
    with lock: runlog.write(f'{k} {seed} {key}\n'); runlog.flush()
    with lock:
        new = key not in db
        if new: db[key] = {'runs': 0, 'first': k}
        db[key]['runs'] += 1
    if new:
        o = os.path.join(W, f'cg.{key}.o')
        subprocess.run(['bash', os.path.join(here, 'dec-stable/stage-codegen.sh'), ll, o], cwd=CWD, env=ENV, capture_output=True)
        if not os.path.exists(o):
            with lock: db[key].update(size='codegen-failed', hunks=10**9)
            os.remove(ll); return k, key
        v = dis_obj(o); sm = difflib.SequenceMatcher(None, ref, v, autojunk=False)
        hunks = sum(1 for tg, *_ in sm.get_opcodes() if tg != 'equal')
        with lock: db[key].update(size=hex(fsize(o, SYM) or 0), hunks=hunks)
        if hunks == 0: found[0] = (key, k)
    # keep the IR of close combinations (for mixing function bodies across runs: irmix.py), once each
    keep = os.path.join(W, f'ir.{key}.ll')
    if db[key].get('hunks', 10**9) <= KEEP_HUNKS and not os.path.exists(keep): os.replace(ll, keep)
    else: os.remove(ll)
    return k, key


t0 = time.time()
with cf.ThreadPoolExecutor(par) as ex:
    futs = [ex.submit(one, k) for k in range(1, n + 1)]
    for i, f in enumerate(cf.as_completed(futs), 1):
        k, key = f.result()
        if key and db[key]['runs'] == 1 and 'hunks' in db[key]:
            say(f'run {k}: NEW combo {key} size {db[key]["size"]} hunks {db[key]["hunks"]} (combos {len(db)})')
        if found[0]:
            say(f'MATCH: combo {found[0][0]} at run {found[0][1]}'); ex.shutdown(wait=False, cancel_futures=True); break
        if i % 100 == 0:
            best = min((v.get('hunks', 1e9), key) for key, v in db.items())
            with lock: json.dump(db, open(db_path, 'w'), indent=1)
            say(f'{i}/{n} runs, {time.time() - t0:.0f}s, {len(db)} combos, best {best[0]} hunks ({best[1]})')
json.dump(db, open(db_path, 'w'), indent=1)
say('done' if not found[0] else 'FOUND')
