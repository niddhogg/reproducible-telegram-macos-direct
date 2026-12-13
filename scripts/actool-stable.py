#!/usr/bin/env python3
"""Re-run the archive's actool (Telegram target, thinned variant) into final-stable/actool/N up to MAX times; report how far the
Assets.car is from the direct download's after substituting the random temp rendition names (UUID+PID+time, not reproducible).
The closest run is kept as final-stable/actool/best (assemble-stable.sh takes its Assets.car).
usage: actool-stable.py MAX"""
import json, os, shlex, shutil, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
L = open(os.path.join(here, 'logs-stable/xcodebuild.log.archive'), errors='replace').read().split('\n')
i = next(k for k, l in enumerate(L) if l.startswith('CompileAssetCatalogVariant thinned') and "in target 'Telegram' from project 'Telegram'" in l)
cd = L[i + 1].strip()[3:]; t = shlex.split(L[i + 2].strip())
ST = os.path.join(here, 'direct/d1333/Telegram.app/Contents/Resources/Assets.car')
env = dict(os.environ, DEVELOPER_DIR='/Applications/Xcode_26.2.app/Contents/Developer')
def info(p): return json.loads(subprocess.run(['xcrun', '--sdk', 'macosx', 'assetutil', '--info', p], capture_output=True, text=True, env=env).stdout)
a = info(ST); s = open(ST, 'rb').read(); best = None
for n in range(int(sys.argv[1])):
    out = os.path.join(here, 'final-stable/actool', str(n)); shutil.rmtree(out, ignore_errors=True); os.makedirs(out)
    x = list(t)
    for opt, val in (('--compile', out), ('--export-dependency-info', out + '/dep'), ('--output-partial-info-plist', out + '/partial.plist')):
        x[x.index(opt) + 1] = val
    r = subprocess.run(x, cwd=cd, env=env, capture_output=True, text=True)
    car = os.path.join(out, 'Assets.car')
    if not os.path.exists(car): sys.exit('actool failed: ' + r.stdout[-400:] + r.stderr[-400:])
    b = info(car); o = open(car, 'rb').read()
    for p, q in zip(a[1:], b[1:]):
        if p.get('RenditionName') != q.get('RenditionName'): o = o.replace(q['RenditionName'].encode(), p['RenditionName'].encode())
    diff = sum(1 for k in range(min(len(s), len(o))) if s[k] != o[k]) + abs(len(s) - len(o))
    print(n, 'bytes differing after name substitution:', diff, flush=True)
    if diff == 0:
        open(os.path.join(out, 'Assets.names-substituted.car'), 'wb').write(o); print('MATCH', out)
    if best is None or diff < best:
        best = diff; shutil.rmtree(os.path.join(here, 'final-stable/actool/best'), ignore_errors=True)
        os.rename(out, os.path.join(here, 'final-stable/actool/best'))
    else:
        shutil.rmtree(out)
    if diff == 0: break
print('kept final-stable/actool/best:', best, 'bytes differing after name substitution')
