#!/usr/bin/env bash
# Compile every C++ translation unit this branch touches with -Werror.
#
# The local build is configured LLVM_ENABLE_WERROR=OFF while premerge builds
# with it on, so warnings that fail CI compile silently here. This is
# syntax-only and takes seconds, unlike reconfiguring and rebuilding.
#
# Usage: bash gnustep-build/werror_sweep.sh [upstream-ref]
set -u
ROOT="${PROJECT_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/llvm-project}"
BASE="${1:-upstream/main}"
cd "$ROOT" || exit 1

BUILD_DIR="${BUILD_DIR:-build}"
if ! "${PYTHON:-/usr/bin/python3}" - "$BASE" "$BUILD_DIR/compile_commands.json" <<'PYTHON'
import json
import os
import shlex
import subprocess
import sys

base, database = sys.argv[1:]
changed = set(subprocess.check_output(
    ["git", "diff", "--name-only", "-z", base], text=True
).split("\0"))
with open(database) as f:
    commands = json.load(f)

failed = False
seen = set()
for entry in commands:
    path = os.path.relpath(os.path.join(entry["directory"], entry["file"]))
    if path not in changed or path in seen or not path.endswith(".cpp"):
        continue
    seen.add(path)
    args = iter(entry.get("arguments") or shlex.split(entry["command"]))
    check = []
    for arg in args:
        if arg == "-o":
            next(args)
        elif arg == "-c":
            check.append("-fsyntax-only")
        else:
            check.append(arg)
    check.append("-Werror")
    if subprocess.run(check, cwd=entry["directory"]).returncode:
        print(f"FAIL {path}", flush=True)
        failed = True
print(f"{len(seen)} translation units swept with -Werror")
sys.exit(failed)
PYTHON
then
    fail=1
else
    fail=0
fi

# LLVM's code_formatter job runs darker (black, restricted to changed lines) as
# well as clang-format, and a C++-only sweep misses it - that is how a wrapped
# self.expect() reached CI. darker is often not installed; say so rather than
# pretend the check ran.
if ! command -v darker >/dev/null 2>&1; then
    echo "darker not found - Python formatting NOT checked (pip install darker)" >&2
else
    PYFILES=()
    while IFS= read -r f; do PYFILES+=("$f"); done \
        < <(git diff --name-only "$BASE"...HEAD | grep '\.py$')
    if [ "${#PYFILES[@]}" -gt 0 ]; then
        if darker --check --diff -r "$BASE"...HEAD "${PYFILES[@]}" >/dev/null 2>&1; then
            printf '%d Python files checked with darker: all clean\n' "${#PYFILES[@]}"
        else
            echo "darker reports formatting differences:" >&2
            darker --check --diff -r "$BASE"...HEAD "${PYFILES[@]}" >&2
            fail=1
        fi
    fi
fi

exit $fail

