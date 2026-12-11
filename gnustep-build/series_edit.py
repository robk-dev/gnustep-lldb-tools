#!/usr/bin/env python3
"""Apply text edits to every commit of a series that contains them.

Each edit replaces one exact text with another, in every commit whose copy
of the file contains it, so a change lands in the commit that introduced the
text and carries through the rest of the series without a rebase. Commits
are rebuilt with plumbing (trees, authors and dates kept). Edited C/C++ files
are passed through clang-format, which leaves an already formatted file
alone.

usage: series_edit.py <repo> <base> <tip> <edits.py> [clang-format]
  edits.py defines EDITS = [(path, old, new[, only-if-file-contains]), ...];
  old may instead be a function of the file's text (new is then ignored)
  and optionally
  MSGS = {commit-subject-prefix: [(old, new), ...]}.
Prints, per edit, the first commit it applied to, then the new tip.
"""
import os, runpy, subprocess, sys, tempfile

repo, base, tip, edits_file = sys.argv[1:5]
clang_format = sys.argv[5] if len(sys.argv) > 5 else None
spec = runpy.run_path(edits_file)
EDITS = spec["EDITS"]
MSGS = spec.get("MSGS", {})


def git(*args, data=None, env=None):
    return subprocess.run(["git", "-C", repo, *args], input=data,
                          capture_output=True, check=True,
                          env={**os.environ, **(env or {})}).stdout


def fmt(path, text):
    if (not clang_format or "GNUstep" not in path
            or not path.endswith((".cpp", ".h", ".c"))):
        return text
    return subprocess.run([clang_format, f"--assume-filename={path}"],
                          input=text.encode(), capture_output=True,
                          check=True).stdout.decode()


paths = sorted({e[0] for e in EDITS})
first = {}
commits = git("rev-list", "--reverse", f"{base}..{tip}").decode().split()
new_parent = None
for n, commit in enumerate(commits, 1):
    subject = git("log", "-1", "--format=%s", commit).decode().strip()
    changed = {}
    for path in paths:
        try:
            text = git("show", f"{commit}:{path}").decode()
        except subprocess.CalledProcessError:
            continue
        new = text
        for i, (p, old, rep, *cond) in enumerate(EDITS):
            if p != path or (cond and cond[0] not in new):
                continue
            if callable(old):  # a transform of the whole file
                changed_text = old(new)
                if changed_text != new:
                    new = changed_text
                    first.setdefault(i, n)
                continue
            if old not in new:
                continue
            if new.count(old) != 1:
                sys.exit(f"{n} {path}: edit {i} matches {new.count(old)} times")
            new = new.replace(old, rep)
            first.setdefault(i, n)
        if new != text:
            changed[path] = fmt(path, new)
    raw = git("cat-file", "commit", commit).decode()
    message = old_message = raw.split("\n\n", 1)[1]
    for prefix, pairs in MSGS.items():
        if subject.startswith(prefix):
            for old, rep in pairs:
                if message.count(old) != 1:
                    sys.exit(f"{n} message: {old[:40]!r} matches "
                             f"{message.count(old)} times")
                message = message.replace(old, rep)
    old_parent = git("rev-parse", f"{commit}^").decode().strip()
    if not changed and message == old_message and (
            new_parent is None or new_parent == old_parent):
        new_parent = commit
        continue
    with tempfile.NamedTemporaryFile() as index_file:
        env = {"GIT_INDEX_FILE": index_file.name}
        git("read-tree", f"{commit}^{{tree}}", env=env)
        for path, text in changed.items():
            mode = git("ls-tree", commit, "--", path).decode().split()[0]
            blob = git("hash-object", "-w", "--stdin",
                       data=text.encode()).decode().strip()
            git("update-index", "--cacheinfo", f"{mode},{blob},{path}",
                env=env)
        tree = git("write-tree", env=env).decode().strip()
    author = {f"GIT_AUTHOR_{k}": git("log", "-1", f"--format=%a{c}",
                                     *(["--date=raw"] if c == "d" else []),
                                     commit).decode().strip()
              for k, c in (("NAME", "n"), ("EMAIL", "e"), ("DATE", "d"))}
    new_parent = git("commit-tree", tree, "-p", new_parent or old_parent,
                     "-F", "-", data=message.encode(),
                     env=author).decode().strip()

for i, edit in enumerate(EDITS):
    where = f"commit {first[i]}" if i in first else "NOT APPLIED"
    print(f"edit {i:2d} {edit[0].rsplit('/', 1)[-1]}: {where}",
          file=sys.stderr)
print(new_parent)
