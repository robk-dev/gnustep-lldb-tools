#!/usr/bin/env python3
"""For each commit M of the series, count the lines it removes or rewrites
that an earlier commit N of the series introduced.

usage: rewrites.py <repo> <base> <tip>
"""
import collections, re, subprocess, sys

repo, base, tip = sys.argv[1:4]
git = lambda *a: subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True, check=True).stdout
commits = git("rev-list", "--reverse", f"{base}..{tip}").split()
index = {c: i + 1 for i, c in enumerate(commits)}
subject = {c: git("log", "-1", "--format=%s", c).strip() for c in commits}

pairs = collections.Counter()
files_by_pair = collections.defaultdict(set)
for m in commits:
    diff = git("diff", "-U0", "--no-renames", f"{m}^", m)
    file = None
    ranges = collections.defaultdict(list)
    for line in diff.splitlines():
        if line.startswith("--- "):
            file = None if line == "--- /dev/null" else line[6:]
        elif line.startswith("@@") and file:
            mo = re.match(r"@@ -(\d+)(?:,(\d+))? ", line)
            start, count = int(mo.group(1)), int(mo.group(2) or 1)
            if count:
                ranges[file].append((start, start + count - 1))
    for f, rs in ranges.items():
        args = []
        for a, b in rs:
            args += ["-L", f"{a},{b}"]
        out = git("blame", "--line-porcelain", *args, f"{m}^", "--", f)
        for l in out.splitlines():
            mo = re.match(r"^([0-9a-f]{40}) \d+ \d+", l)
            if mo and mo.group(1) in index:
                n = mo.group(1)
                pairs[(index[n], index[m])] += 1
                files_by_pair[(index[n], index[m])].add(f.rsplit("/", 1)[-1])

for (n, m), cnt in sorted(pairs.items()):
    print(f"PR {n:2} <- rewritten by PR {m:2}: {cnt:4} lines  {', '.join(sorted(files_by_pair[(n, m)]))}")
