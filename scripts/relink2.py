#!/usr/bin/env python3
"""Relink one executable of the archive for both archs into final/bin/NAME (universal, stripped like Xcode, ad-hoc signed),
with the Xcode path inside -add_ast_path entries spelled as on Telegram's CI (/Applications/Xcode.app: it only changes
the LC_UUID) and optional reordering of link flags (SwiftPM emits each target's -l/-framework groups in Swift Dictionary
order, random per PIF generation).
usage: relink2.py NAME STRIPFLAGS [--move 'TOKENS|after|ANCHOR' ...]     e.g. --move '-lsqlite3|after|-framework IOSurface'"""
import os, shlex, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
XC, CI = '/Applications/Xcode_26.2.app', '/Applications/Xcode.app'
name, stripflags = sys.argv[1], sys.argv[2].split()
rest = sys.argv[3:]; exports = None
if '--exports' in rest: k = rest.index('--exports'); exports = rest[k + 1]; del rest[k:k + 2]
moves = [a.split('|') for a in rest if a != '--move']
env = dict(os.environ, DEVELOPER_DIR=XC + '/Contents/Developer', SOURCE_DATE_EPOCH=os.environ.get('REPRO_EPOCH', '1796143396'))
out = os.path.join(here, os.environ.get('REPRO_FINAL', 'final'), 'bin'); os.makedirs(out, exist_ok=True)
def ast(tokens):
    for k in range(len(tokens) - 2):
        if tokens[k] == '-add_ast_path' and tokens[k + 1] == '-Xlinker': tokens[k + 2] = tokens[k + 2].replace(XC, CI)
    return tokens
def move(t, what, where, anchor):
    w, a = what.split(), anchor.split()
    for i in range(len(t) - len(w) + 1):
        if t[i:i + len(w)] == w: del t[i:i + len(w)]; break
    else: sys.exit(f'move: {what} not found')
    for i in range(len(t) - len(a) + 1):
        if t[i:i + len(a)] == a:
            j = i + len(a) if where == 'after' else i; t[j:j] = w; return t
    sys.exit(f'move: anchor {anchor} not found')
thin = {}
for arch in ('x86_64', 'arm64'):
    c = subprocess.run([sys.executable, os.path.join(here, 'logcmd.py'), 'Ld ', f'/Binary/{name} normal {arch}'], capture_output=True, text=True).stdout.strip()
    cd, cmd = c.split(' && ', 1); t = shlex.split(cmd); o = []; i = 0; w = os.path.join(out, arch); os.makedirs(w, exist_ok=True); n = 0
    while i < len(t):
        x = t[i]
        if x == '-o': o += ['-o', os.path.join(w, name)]; i += 2; continue
        if x.startswith('@') and x.endswith('.resp'):
            r = shlex.split(open(x[1:]).read()); n += 1; p = os.path.join(w, f'{name}.r{n}.resp')
            open(p, 'w').write(' '.join(shlex.quote(y) for y in ast(r))); o.append('@' + p); i += 1; continue
        if x.endswith('_dependency_info.dat'): o.append(os.path.join(w, 'dep.dat')); i += 1; continue
        o.append(x); i += 1
    o = ast(o)
    for what, where, anchor in moves: o = move(o, what, where, anchor)
    o += os.environ.get('REPRO_EXTRA_LDFLAGS', '').replace('{arch}', arch).split()
    if exports: o += ['-Xlinker', '-exported_symbols_list', '-Xlinker', os.path.join(exports, f'sharedcore-exports-{arch}.txt')]
    r = subprocess.run(o, cwd=cd[3:], env=env, capture_output=True, text=True)
    if r.returncode: sys.exit(r.stderr[-2000:])
    thin[arch] = os.path.join(w, name)
uni = os.path.join(out, name)
subprocess.run(['lipo', '-create', thin['x86_64'], thin['arm64'], '-output', uni], check=True, env=env)
subprocess.run(['xcrun', 'strip'] + stripflags + [uni], check=True, env=env)
subprocess.run(['codesign', '-f', '-s', '-', uni], check=True, env=env, capture_output=True)
print(subprocess.run(['dwarfdump', '--uuid', uni], capture_output=True, text=True).stdout.strip())
