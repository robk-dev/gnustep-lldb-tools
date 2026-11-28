#!/bin/bash
# Drive an in-progress rebase: on each conflict stop, take the incoming side in
# the files adapt.py knows, adapt, and continue. Stops on anything else.
A="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/adapt.py"
cd "${WORKTREE:?set WORKTREE to the rebase worktree}"
while [ -d .git/rebase-merge ] || [ -d "$(git rev-parse --git-path rebase-merge)" ]; do
  conflicted=$(git diff --name-only --diff-filter=U)
  if [ -z "$conflicted" ]; then
    echo "rebase stopped without conflicts (exec failure?)"; git status --short | head; exit 3
  fi
  echo "== conflict at $(cat "$(git rev-parse --git-path rebase-merge)/stopped-sha" 2>/dev/null | cut -c1-12): $conflicted"
  /usr/bin/python3 "$A" --resolve || exit 2
  still=$(git diff --name-only --diff-filter=U | while read f; do grep -l '^<<<<<<<' "$f"; done)
  if [ -n "$still" ]; then echo "UNHANDLED conflict in: $still"; exit 2; fi
  git add $conflicted
  GIT_EDITOR=true git rebase --continue >/dev/null 2>&1
done
echo "rebase complete: $(git log -1 --format='%h %s')"
