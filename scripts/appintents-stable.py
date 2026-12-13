#!/usr/bin/env python3
"""Re-run the archive's appintentsmetadataprocessor for the Telegram target into final-stable/appintents/N until the
Metadata.appintents files equal the direct download's byte for byte (their JSON key / list order is random per run).
Exits with an error if no run matched.
usage: appintents-stable.py MAX_RUNS      (200 is plenty)"""
import filecmp, os, shlex, shutil, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
log = open(os.path.join(here, 'logs-stable/xcodebuild.log.archive'), errors='replace').read().split('\n')
i = log.index("ExtractAppIntentsMetadata (in target 'Telegram' from project 'Telegram')")
cd = log[i + 1].strip()[3:]; t = shlex.split(log[i + 2].strip())
store = os.path.join(here, 'direct/d1333/Telegram.app/Contents/Resources/Metadata.appintents')
env = dict(os.environ, DEVELOPER_DIR='/Applications/Xcode_26.2.app/Contents/Developer')
for n in range(int(sys.argv[1])):
    out = os.path.join(here, 'final-stable/appintents', str(n)); shutil.rmtree(out, ignore_errors=True); os.makedirs(out)
    a = list(t); a[a.index('--output') + 1] = out
    r = subprocess.run(a, cwd=cd, env=env, capture_output=True, text=True)
    m = os.path.join(out, 'Metadata.appintents')
    if r.returncode or not os.path.isdir(m): sys.exit('run failed: ' + r.stderr[-500:])
    same = [f for f in os.listdir(store) if os.path.exists(os.path.join(m, f)) and filecmp.cmp(os.path.join(store, f), os.path.join(m, f), shallow=False)]
    print(n, 'identical:', sorted(same), 'of', sorted(os.listdir(store)), flush=True)
    if len(same) == len(os.listdir(store)) and sorted(os.listdir(m)) == sorted(os.listdir(store)): print('MATCH', m); break
    shutil.rmtree(out)
else:
    sys.exit(f'no run in {sys.argv[1]} gave the download\'s Metadata.appintents: run again with more runs')
