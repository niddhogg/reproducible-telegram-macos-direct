#!/usr/bin/env python3
"""Write the three compile scripts the step() search uses, from YOUR Stable archive log (logs-stable/xcodebuild.log.archive):
  dec-stable/flb-arm.sh       the archive's real frontend job for ChatNeuralActivityView.swift (arm64, batch mode as in the
                              build), outputs redirected to dec-stable/flb-arm/{out.$1.o,t.$1.*}   (fastlot.py runs it)
  dec-stable/stage-irgen.sh   the same job stopped after the Swift optimizer: -emit-irgen -> dec-stable/stage/irgen.$1.ll
  dec-stable/stage-codegen.sh IN.ll OUT.o: LLVM optimization and code generation of such a .ll with the job's flags
usage: make-step-jobs.py        (run from the work folder that holds logs-stable/; needs the Stable build tree)"""
import glob, os, shlex, subprocess, sys

here = os.path.dirname(os.path.abspath(__file__))
TREE = '/Users/mikerenoir/build-Stable/telegrammacos'
MOD, FILE, ARCH = 'NeuralActivityUI', 'ChatNeuralActivityView.swift', 'arm64'
log = os.path.join(here, 'logs-stable/xcodebuild.log.archive')
dec = os.path.join(here, 'dec-stable'); os.makedirs(os.path.join(dec, 'flb-arm'), exist_ok=True); os.makedirs(os.path.join(dec, 'stage'), exist_ok=True)
env = dict(os.environ, HOME='/Users/mikerenoir', DEVELOPER_DIR='/Applications/Xcode_26.2.app/Contents/Developer', SOURCE_DATE_EPOCH='1796051901')

# 1. the driver command of the module (as the archive ran it), then the frontend jobs it plans
drv = next(l for l in open(log, errors='replace') if 'builtin-SwiftDriver -- ' in l and f'-module-name {MOD} ' in l and f'{ARCH}-apple' in l)
args = drv.split('builtin-SwiftDriver -- ', 1)[1].strip().replace(' -incremental', '')
jobs = subprocess.run(f'{args} -###', shell=True, cwd=TREE, env=env, capture_output=True, text=True).stdout.splitlines()
def primaries(j):
    t = shlex.split(j); return [t[k + 1] for k in range(len(t) - 1) if t[k] == '-primary-file']


a = shlex.split(next(j for j in jobs if '-primary-file' in j and any(p.endswith('/' + FILE) for p in primaries(j))))

# 2. the explicit module map the job reads lives in a temporary folder of the build; use an existing one if it is gone
for i, x in enumerate(a):
    if x == '-explicit-swift-module-map-file' and not os.path.exists(a[i + 1]):
        found = sorted(glob.glob(os.path.join(os.path.dirname(os.path.dirname(a[i + 1])), f'TemporaryDirectory.*/{MOD}-dependencies-1.json')), key=os.path.getmtime)
        if not found: sys.exit(f'{a[i + 1]} is missing and no other {MOD}-dependencies-1.json exists: rerun the archive step')
        a[i + 1] = found[-1]

SUPP = ('-emit-dependencies-path', '-emit-const-values-path', '-emit-reference-dependencies-path', '-serialize-diagnostics-path')


def q(x): return '"' + x + '"' if '$1' in x else shlex.quote(x)


def redirect(tokens, out_o, tdir):
    r = []; i = 0
    while i < len(tokens):
        x = tokens[i]
        if x == '-o' and tokens[i + 1].endswith(FILE.replace('.swift', '.o')): r += ['-o', out_o]; i += 2; continue
        if x in SUPP and FILE.replace('.swift', '.') in tokens[i + 1]:
            r += [x, os.path.join(tdir, 't.$1.' + tokens[i + 1].rsplit('.', 1)[1])]; i += 2; continue
        r.append(x); i += 1
    return r


fl = os.path.join(dec, 'flb-arm')
lines = [' '.join(q(x) for x in redirect(a, os.path.join(fl, 'out.$1.o'), fl)), f'rm -f "{fl}"/t.$1.*']
open(os.path.join(dec, 'flb-arm.sh'), 'w').write('\n'.join(lines) + '\n')

st = os.path.join(dec, 'stage')
ir = redirect(a, os.path.join(st, 'irgen.$1.ll'), st); ir[ir.index('-c')] = '-emit-irgen'
open(os.path.join(dec, 'stage-irgen.sh'), 'w').write(' '.join(q(x) for x in ir) + f'\nrm -f "{st}"/t.$1.*\n')

drop2 = SUPP + ('-index-store-path', '-index-unit-output-path', '-const-gather-protocols-file', '-explicit-swift-module-map-file',
                '-emit-module-path', '-emit-module-doc-path', '-emit-module-source-info-path', '-emit-objc-header-path')
cg = []; i = 0
while i < len(a):
    x = a[i]
    if x == '-primary-file': i += 2; continue
    if x.endswith('.swift'): i += 1; continue
    if x in drop2: i += 2; continue
    if x == '-o': cg += ['-o', 'OUTPATH']; i += 2; continue
    cg.append(x); i += 1
cmd = ' '.join(shlex.quote(x) for x in cg).replace('OUTPATH', '"$2"') + ' "$1"'
open(os.path.join(dec, 'stage-codegen.sh'), 'w').write('#!/bin/bash\n# stage-codegen.sh IN.ll OUT.o: LLVM optimization + code generation of an emitted .ll, with the archive job\'s flags\n' + cmd + '\n')
print('wrote', *(os.path.join('dec-stable', n) for n in ('flb-arm.sh', 'stage-irgen.sh', 'stage-codegen.sh')))
