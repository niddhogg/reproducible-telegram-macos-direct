#!/usr/bin/env python3
"""Print the shell command of the first archive-log task whose header line starts with PREFIX and contains all SUBSTRINGS.
usage: logcmd.py PREFIX SUBSTRING...   (prints 'cd DIR && COMMAND')"""
import os, sys
log = os.environ.get('REPRO_ARCHIVE_LOG') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logs/xcodebuild.log.archive')
prefix, subs = sys.argv[1], sys.argv[2:]
lines = open(log, errors='replace').read().split('\n')
for i, l in enumerate(lines):
    if l.startswith(prefix) and all(s in l for s in subs):
        cd = lines[i + 1].strip(); cmd = lines[i + 2].strip()
        assert cd.startswith('cd '), cd
        print(cd + ' && ' + cmd); sys.exit(0)
sys.exit('not found')
