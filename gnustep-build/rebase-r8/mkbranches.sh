#!/bin/bash
# Recreate local upstream-pr/NN-<slug> branches from gnustep/pr-series-r8.
# PRs 2-4 are cut as single commits on BASE (default upstream/main); the rest
# stay stacked. Set BASE to the series' base after fetching a newer main.
cd "${WORKTREE:?set WORKTREE to the rebase worktree}"
BASE="${BASE:-upstream/main}"
for b in $(git branch --list 'upstream-pr/*' --format='%(refname:short)'); do git branch -D -q "$b"; done
i=0
for c in $(git rev-list --reverse $BASE..gnustep/pr-series-r8); do
  i=$((i+1)); nn=$(printf %02d $i)
  slug=$(git log -1 --format=%s $c | sed -E 's/^(\[[^]]*\])+ *//; s/`//g' | tr 'A-Z' 'a-z' | sed -E 's/[^a-z0-9]+/-/g; s/^-|-$//g' | cut -d- -f1-5)
  if [ $i -ge 2 ] && [ $i -le 4 ]; then
    tree=$(git merge-tree --write-tree --merge-base=$c~1 $BASE $c | head -1) || { echo "PR $nn does not apply alone"; exit 1; }
    new=$(GIT_AUTHOR_NAME="$(git log -1 --format=%an $c)" GIT_AUTHOR_EMAIL="$(git log -1 --format=%ae $c)" GIT_AUTHOR_DATE="$(git log -1 --format=%aD $c)" git commit-tree $tree -p $BASE -F <(git log -1 --format=%B $c))
    git branch -q "upstream-pr/$nn-$slug" $new
  else
    git branch -q "upstream-pr/$nn-$slug" $c
  fi
done
echo "$(git branch --list 'upstream-pr/*' | wc -l) branches"
