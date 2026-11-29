# The r8 rebase (2026-11-28)

These are the scripts used to move `gnustep/pr-series` from `dc057e33a1be`
to upstream `2e6a92abfd76`, producing `gnustep/pr-series-r8`. They are kept
as a record, and for reuse on the next rebase.

- `adapt.py` makes idempotent source adaptations to upstream API changes:
  - the Clike pattern: no TypeSystemClang in `GNUstepObjCRuntime.cpp`;
  - StringRef `GetIndexOfChildWithName` and `LookupRuntimeSymbol`;
  - Makefile.rules relying on upstream's Windows `DEBUG_INFO_FLAG`.

  It was run as `git rebase -i --exec "python3 adapt.py && (git diff --quiet || git commit -a --amend --no-edit -q)" upstream/main`.
- `rebase-drive.sh` resolves each conflict stop: it takes the incoming side in
  the files `adapt.py` knows, re-adapts, and continues. This is correct only
  because those conflicts were adaptation-only.
- `split15.py` reduced the old commit 15 to its strings-only half. The
  numbers half is the rest, so the tree after both equals the old commit.
- `mkbranches.sh` recreates the local `upstream-pr/NN-*` branches. PRs 2–4 are
  single commits on main, made with `git merge-tree` and `commit-tree`; the
  rest point into the stack.

Per-commit clang-format used `clang/tools/clang-format/git-clang-format` with
`--extensions cpp,c,h,inc`, so that `.m` tests, whose breakpoint line numbers
are absolute, were left alone.

Added 2026-11-29:
- `syncheck.py <build> <main-src> <worktree> <files...>` syntax-checks files
  from another worktree, using the main build's `compile_commands.json`. The
  worktree's own include directories come first. Headers are checked
  through every `.cpp` in their directory. Use it to check a commit without
  rebuilding.
- `rewrites.py <repo> <base> <tip>` lists, for each commit, how many lines
  of each earlier commit of the series it rewrites. A large count where the
  later commit is a fix, not a generalization, means the earlier PR is
  weaker on its own than it should be. That's how the PR 5–7 issues were
  found; see ACTIONS.md §7.
