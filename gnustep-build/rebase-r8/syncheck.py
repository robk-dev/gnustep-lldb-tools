#!/usr/bin/env python3
"""Syntax-check worktree files using the main build's compile commands.

usage: syncheck.py <build-dir> <main-src> <worktree> <file>...
Files are paths relative to the source root. Headers are checked through
every .cpp in the same directory.
"""
import json, os, shlex, subprocess, sys

build, main_src, wt = (os.path.abspath(a) for a in sys.argv[1:4])
files = sys.argv[4:]
db = {os.path.normpath(e["file"] if os.path.isabs(e["file"]) else os.path.join(e["directory"], e["file"])): e
      for e in json.load(open(os.path.join(build, "compile_commands.json")))}

targets = set()
for f in files:
    if f.endswith((".h", ".inc")):
        d = os.path.dirname(f)
        targets.update(os.path.join(d, x) for x in os.listdir(os.path.join(wt, d)) if x.endswith(".cpp"))
    elif f.endswith(".cpp"):
        targets.add(f)

failed = 0
for t in sorted(targets):
    e = db.get(os.path.join(main_src, t))
    if not e:
        print(f"SKIP (no compile command) {t}")
        continue
    args = shlex.split(e["command"]) if "command" in e else list(e["arguments"])
    out, skip = [], False
    for a in args:
        if skip:
            skip = False
            continue
        if a in ("-o", "-MF", "-MT", "-MQ"):
            skip = True
            continue
        if a in ("-c", "-MD", "-MMD") or a.startswith("-gsplit-dwarf"):
            continue
        out.append(a)
    # The worktree's own include dirs first, so its headers win.
    extra = []
    for a in out:
        if a.startswith("-I") and a[2:].startswith(main_src):
            extra.append("-I" + wt + a[2 + len(main_src):])
    cmd = [out[0]] + extra + [a for a in out[1:] if os.path.normpath(a) != os.path.join(main_src, t)] + ["-fsyntax-only", os.path.join(wt, t)]
    r = subprocess.run(cmd, cwd=e["directory"], capture_output=True, text=True)
    status = "OK  " if r.returncode == 0 else "FAIL"
    print(f"{status} {t}")
    if r.returncode:
        failed += 1
        print(r.stderr[-4000:])
sys.exit(1 if failed else 0)
