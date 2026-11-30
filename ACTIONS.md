# Actions for Rob

This is your to-do list for getting the GNUstep LLDB series upstream, kept up
to date by Claude. Background and the reasons behind each step are in
`HANDOVER.md`. The full plan, agreed on 2026-11-28, lives in Claude's plan
file and is summarised here.

Everything upstream goes out **by your hand and in your own words**: PRs,
comments, Discourse posts and DMs. The drafts are only starting points.

Last updated: 2026-11-28.

---

## 1. Do now

- [x] `sudo apt install ccache libicu-dev libgnutls28-dev libxslt1-dev libcurl4-gnutls-dev python3-pexpect python3-psutil` (done 2026-11-28).
- [ ] **Check that GitHub's "Keep my email addresses private" is still
      off**: <https://github.com/settings/emails>. Otherwise, the squash-merge
      dialog substitutes a noreply address (#216710 hit this). See
      `drafts/github-email-setting.md`.
- [ ] **Post the #216711 merge ping.** The PR has been approved by Michael137
      since 2026-08-17, and premerge is green. You don't have commit access,
      so someone has to press merge. Draft: `drafts/pr-216711-ping.md`.
- [ ] **DM David Chisnall.** The draft `drafts/dm-davidchisnall.md` was
      refreshed on 2026-11-29 and is ready for your rewrite. Then wait up to
      about 7 days for his answer before the RFC follow-up.
- [x] **More memory for WSL**: raised to 20 cores and about 19.7 GB
      (2026-11-29).
- [x] **Push `ci/r8-validation` to the fork, and push the tools repo**:
      approved 2026-11-29. `ci/r8-validation` is the r8 tip plus one
      fork-only commit that runs the GNUstep workflow on push, together
      with the plugin's unit tests and BuildScript. Nothing goes upstream.
- [ ] **Codex round 3 is blocked by OpenAI's content filter.** It flagged
      the security-audit brief twice ("possible cybersecurity risk"), once
      even after it was re-worded as a robustness review. Options:
      (a) apply for OpenAI's access programme for security work, as the
      error suggests;
      (b) recommended: run Codex with the round-2 style correctness prompt
      (that one passed) on the r8 changes, i.e. the Clike adaptation and the
      splits, and leave the robustness side to the Claude workflow and the
      dynamic tests;
      (c) skip Codex this round.
- [ ] **Approve the cleanup list** (section 6) once Claude has filled in the
      sizes.

## 2. Decisions so far

| Date | Decision |
|---|---|
| 2026-11-28 | **Audit depth: full.** A multi-agent Claude audit (5 lanes, each adversarially verified), a Codex round 3 with a security brief, and dynamic testing (ASan/UBSan, libFuzzer, a hostile inferior, mutated core files). |
| 2026-11-28 | **Commitment in the RFC follow-up:** you own the GNUstep CI (watch, triage, fix or revert) and review GNUstep-plugin changes. You propose adding yourself to `lldb/Maintainers.md` after the first few PRs land. |
| 2026-11-28 | **Split PRs 15 and 19**, so the series becomes 29 PRs. Done in `gnustep/pr-series-r8`: 15 is now 15 (strings, +765) and 16 (numbers, dates and data, +516); 19 is now 20 (runtime ivars, +709) and 21 (the formatter fallback, +312). |
| 2026-11-28 | **Comms order:** DM David first. Post the RFC follow-up after his answer, or after about a week. |
| 2026-11-28 | **CI shape:** keep the 64-minute cold run. It's in line with sycl-tests (66 min median) and mlir-spirv-tests (64), on the same free runners, and boomanaiden154 approved sycl at "~1 hour" (#184174). Changes to PR 4:<br>• build an explicit target list instead of `lldb-test-depends`;<br>• save the compiler cache only from scheduled or manual runs;<br>• set `timeout-minutes: 120`;<br>• bump ccache-action to v1.2.25.<br>The daily run is what gives PRs a warm cache. Upstream's 10 GB cache pool turns over in about 36 hours, and PR caches aren't shared between PRs. |

## 3. Comms queue

| # | What | Draft | Waiting on | Earliest | Done |
|---|---|---|---|---|---|
| 1 | #216711 merge ping | `drafts/pr-216711-ping.md` | nothing | now | [ ] |
| 2 | DM to David Chisnall | `drafts/dm-davidchisnall.md` (refreshed 2026-11-28) | nothing | now | [ ] |
| 3 | RFC follow-up on <https://discourse.llvm.org/t/91623> | `drafts/rfc-followup-ci.md` | David's answer, or about 7 days; the audit and validation results | about 2026-12-05 | [ ] |
| 4 | Invite @fseiffert and @mcarans to test the fork branch | part of 3, plus `TESTING.md` (to be written) | 3 | with 3 | [ ] |
| 5 | Ask Jonas for an explicit OK before the first plugin PR (5) | part of 3 | 3 | with 3 | [ ] |
| 6 | Request commit access | none | 3–5 merged PRs | later | [ ] |

The RFC follow-up should be honest about the size: 29 PRs, about 6.2k lines
of production code, 3.8k of tests and 0.3k of CI. The RFC said 8.7k lines in
20 PRs.

## 4. PR queue

Keep at most 2–3 open at a time.

| PR | Branch (on the fork) | What | State | Upstream | Reviewers to tag |
|---|---|---|---|---|---|
| 1 | `lldb-dwarf-objc-msvc-inheritance` | MSVC ObjC DWARF crash fix | approved, needs merging | #216711 | Michael137 |
| 2 | to be re-cut as a single commit on main | Shell helper: GNUstep flags only when asked | ready after the rebase | — | DavidSpickett, labath |
| 3 | to be re-cut | Shell helper: `--no-debug-info` | ready after the rebase | — | DavidSpickett, labath |
| 4 | to be re-cut | the GNUstep CI workflow | the CI changes above, then a fork run | — | boomanaiden154, DavidSpickett, JDevlieghere |
| 5 | `upstream-pr/05-*` (renumbered) | class descriptors, ISA map, dynamic types | after Jonas's OK and PR 4's review | — | davidchisnall, Michael137, Teemperor, JDevlieghere |
| 6– | `upstream-pr/NN-*` | the rest, in order (HANDOVER §4) | one at a time | — | per area (below) |

**Reviewers by area:**
- libobjc2 ABI: davidchisnall (theraven)
- Linux and the test suite: DavidSpickett, labath
- expressions, formatters and thread plans: Michael137, jimingham
- type-system use: Teemperor
- API conventions: bulbazord
- CI: boomanaiden154
- overall: JDevlieghere

**Milestones:**
- M1: harness and CI (2–4)
- M2: core runtime (5–12), followed by a short progress note on the RFC
- M3: formatters
- M4: DeclVendor, MinGW and the rest

## 5. Checklist for each PR (you)

1. Read the diff (`git show upstream-pr/NN-*`) and Claude's reviewer guide
   (`drafts/prs/NN-*.md`). The AI policy says you must have read every line
   and be able to answer questions about it.
2. Write the PR description yourself: motivation, approach, impact and open
   questions. End it with `Assisted-by: Claude Code`, because LLVM
   squash-merges and the description becomes the commit message.
3. Push the branch to the fork, open the PR against `llvm/llvm-project:main`,
   and tag the reviewers. If it depends on an unmerged PR, say "depends on #X;
   review only the last commit".
4. Answer review comments in your own words. Claude analyses each comment,
   prototypes the change in the owning commit, re-runs the checks and gives you
   a branch to force-push.
5. After a merge, Claude rebases the rest of the series and refreshes the
   #216709 umbrella description for you to paste.

## 5b. Small first PRs the audit turned up (your call)

These fix code that is **already upstream**, found while auditing our copies
of it. Each is one commit on `2e6a92abfd76` (the series base) and applies
cleanly to current main. They are independent of the series, and of each
other. That is the "start with small contributions" the AI policy
recommends. Descriptions and reviewer guides:
`drafts/prs/upstream-fix-*.md`.

1. **`upstream-fix/stringprinter-sizes`**: StringPrinter computed its buffer
   size in 32 bits. With a length of 2^31 or more (uncapped, or a large
   `target.max-string-summary-length`), it wrapped to a small buffer, which
   the dump then walked past. **Reproduced on Linux: LLDB crashes**
   (SIGSEGV in `DumpEncodedBufferToStream`) on `frame variable` of a
   `char16_t` array of 2^31 + 8 elements. The new unit test and Shell test
   both fail without the fix and pass with it. With the fix: the whole
   Shell suite (626 pass, 0 failures), 110 string and data-formatter API
   tests and the 39 formatter unit tests all pass. **Recommended first.**
2. **`upstream-fix/objc-exception-nil`**: Apple's ObjC exception recognizer
   stores an empty value when what is thrown has no dynamic type
   (`@throw nil`), and `frame variable` at the throw then crashes. It's the
   same one-line fix as the series' GNUstep recognizer, whose Shell test
   crashed without it. The new API test only runs on macOS, and upstream's
   macOS premerge skips LLDB's tests, so it runs on the fork's macOS
   workflow (`ci/macos-validation`). **Confirmed on macOS 15** (run
   46333751070): without the fix LLDB crashes at `frame variable`, in
   `ValueObject::Dump` on the empty value; with it the test passes, and
   `lang/objc` plus `data-formatter-objc` give 101 passed, 0 failed. The
   first two runs found three mistakes in the new test (now fixed; branch
   `190e972fdb8c`), listed in the draft's guide.
3. **`upstream-fix/class-table-dump-copy`**: `language objc class-table dump`
   iterates over a copy of the ISA map. **No upstream reproducer:** Apple's
   descriptors don't add to the map, so this is NFC there, and upstream's
   small GNUstep runtime never fills the map at all. It only mattered
   for the GNUstep descriptors before the audit, and the series fixed those
   directly. It adds the first test of the command (macOS). **Recommended:
   hold it**, and offer it only if a reviewer of the GNUstep PRs asks. The
   RFC follow-up draft now says two fixes plus this one.

## 6. Cleanup list (nothing is deleted until you tick it)

Claude fills in sizes before you decide.

**WSL**
- [ ] `~/code/llvm-project/build-old-20261123` (8.9 GB): the pre-restore
      build, moved aside. Nothing uses it now: `build/` has its own
      `clang-format` since 2026-11-30.
- [ ] `~/fuzz-work` (1.2 GB): the dynamic tests' inputs and results. Most of
      it is the 13 D-8 cores (about 80 MB each), which can go now; keep
      `core-mutants/hang-501.core` and `crash-658.core` (D-7 and D-10) until
      the decision above.
- [ ] `~/code/llvm-asan` (2.9 GB) and its `build-asan` (7.3 GB): the
      sanitizer worktree and build, on the local-only branch
      `gnustep/audit-fuzzers`. Worth keeping while PRs are in review, to
      re-run the fuzzers after a change to the parsers or readers.
- [ ] `~/code/llvm-project/build-stage1` (1.1 GB): replaced by the system
      clang 21.
- [ ] `~/gnustep-src/build` (4.7 MB): a stale libobjc2 build from Ubuntu 24.
- [ ] Old local branches whose fork copies are identical, plus
      `stash@{0}`.
- [ ] Prune the 39 `backup/*` tags down to r3-final, r4-final, r7,
      r7-pre-rebase and the r8 ones.
- [ ] `git worktree prune`, for the dead `wt17` entry.
- **Keep** `~/code/gnustep-lldb-tools__INITIAL`. Your `llvm_lldb_debug` MCP
  server runs `lldb_mcp/lldb_mcp.py` from it (registered in
  `~/.claude.json`). If you want it gone, move `lldb_mcp/` into this repo
  first and re-register the server.

**Windows**
These are all small (about 120 MB together), so clearing them is mostly tidiness:
- [ ] `C:\tmp\claude-r4` (4.5 MB), and the old logs in `C:\tmp\w` (0.3 MB).
- [ ] `C:\code\gnustep-src-mingw` (115 MB), `llvm_archive` (1.2 MB),
      `gnustep-prefix-mingw-static` (1.6 MB), `gnustep-patches` (4 KB).
- **Keep** `C:\code\libobjc2`: it is the source tree of the MSVC libobjc2
  build in `C:\code\libobjc2-build`.

**Fork**
- [ ] The `windows/round4` tag, and old experiment branches (`msys-garbage`,
      `add-msys*`, `cleanup-*`, `msys2-setup*`, `post-msys-fixes`,
      `gnustep/wave1`, `gnustep/review-base`, `base-point`).

## 7. What Claude is doing meanwhile

- [x] Restore the GNUstep stack (now in `~/opt/gnustep`) and a fresh `build/`
      using clang 21 and ccache.
- [x] Rebase onto current main (`2e6a92abfd76`): `gnustep/pr-series-r8`, 29
      commits. It includes:
      - adapting to the Clike work: `GNUstepObjCRuntime.cpp` is free of
        TypeSystemClang, and uses `GetScratchTypeSystemForLanguage` plus the
        generic `CompilerType` type classes;
      - the StringRef API changes;
      - relying on upstream's new Windows `DEBUG_INFO_FLAG`, with a MinGW
        default added (to be checked on Windows);
      - splitting PRs 15 and 19;
      - the CI changes;
      - re-cutting PRs 2–4 as single commits on main.

      Every commit is clang-format clean.
- [x] Baseline on the restored machine, at the old tip: 211 + 29 unit tests,
      18/18 GNUstep tests and BuildScript, all passing.
- [x] **Audit round 3 done.**
  - The findings, verified: 3 blockers, 12 should-fix, 10 nits and 3 plausible (2 refuted).
  - All are fixed in their owning commits, with regression tests where possible.
  - Every commit is clang-format clean.
  - Details: `drafts/security-audit-r3-report.md` and `-response.md`.
- [x] A syntax-only compile of each of the 29 commits: all OK.
- [x] **2026-11-29: a per-PR standalone check.** `rewrites.py` lists which
      later commits rewrite which earlier PR's lines. Reading PRs 5–7 on
      their own turned up three things, now fixed in the PR that introduces
      the code:
      - PR 5 negated a signed instance size (undefined at `INT64_MIN`).
        Later the same day: a negative size is minus the class's own ivar
        size, not an instance size, so PRs 5 and 9 now record it as unknown,
        as PR 20 does;
      - PR 6 used `std::mutex` without `<mutex>`;
      - PR 7's step-through plan could collect a stale result after a
        failed setup, and could leave its pre-resume action behind. PR 9's
        guards for the plan moved into PR 7.

      The tip is byte-identical. PR 9's message is reworded to match.
      Same day: PR 8 no longer moves a helper function (PR 6 now adds its
      own after the existing one), and **PR 4's workflow builds with
      `-DCLANG_ENABLE_CIR=OFF`**. Upstream turned ClangIR on by default on
      2026-10-21 (#221291), which drags MLIR into every clang build: 545 of
      4,239 compiles for the CI's targets. The 64-minute figure predates
      that, so the fork run needs repeating.
      Backup tags: `backup/pr-series-r8-pre-{pr5fix,pr6inc,pr7plan,msg9,order6,cir}-20261129`.
- [x] **The rebased tip is built and tested locally (2026-11-29):**
      - 22/22 GNUstep Shell and API tests, including the 3 new audit
        regression tests and PR 2's BuildScript test;
      - 224 unit tests pass (3 skipped by design), plus 32/32 language unit
        tests;
      - BuildScript: 5 pass, 2 unsupported (MSVC only);
      - `-Werror` sweep clean; clang-format and darker clean.

      The first run found a broken new unit test, `RealizedTypeMustFitTheIvar`:
      its type system wasn't shared, so `GetByteSize` failed. It's fixed in
      PR 20. Whole Shell suite: 644 pass, 187 unsupported, 6 expected
      failures, **0 failures**.
- [x] Each new Shell regression test fails against the pre-audit plugin
      code: two out-of-memory aborts and a SIGSEGV. It passes with the
      fixes. Details: `drafts/security-audit-r3-response.md`.
- [x] **Each commit on its own, on Linux** (`verify_commits.sh`, with
      `NICE=10 NINJA_ARGS="-j5 -l 15" LIT_ARGS="-j 5"`, about 75 minutes for
      all 29). Final run, 2026-11-29, on tip `dde507cc4594`: all 29 build
      and are `-Werror` clean, and pass every unit test and every GNUstep
      Shell and API test present at that commit, with none unsupported. The
      lit count grows from 1 (upstream's `objc-gnustep-print.m`, which
      passes at PR 1) to 22 at the tip. Windows per-commit is still D6.
      The first run (2026-11-29): every commit builds and is `-Werror`
      clean, and every unit test passes. But the three audit Shell tests
      failed at PRs 15–23. They used `%inferior_target`/`%inferior_abi`,
      which only exist from PR 24 (MinGW). They now use the old RUN lines in
      PRs 15, 17 and 18, and PR 24 converts them along with the other nine.
      The same day's rewrite-pair review (`rewrites.py`) changed two more
      things in their owning commits:
      - PRs 5 and 9 record a non-positive instance size as unknown (see
        above);
      - PR 21 adds the NSURL provider in its final form. Its fallback to
        Apple's provider could never run, and its comment pointed at a date
        provider that has no such fallback. PR 22 now only adds the
        NSException and NSError providers.

      The tip tree is byte-identical throughout. Backup tags:
      `backup/pr-series-r8-pre-{runlines,size-url}-20261129`.
      `verify_commits.sh` now keeps each commit's lit log (`lit-<sha>.log`).
- [x] **D1: the whole API suite at the base and at the tip, on Linux**
      (2026-11-29). Base `2e6a92abfd76`: 1124 pass, 269 unsupported, 16
      expected failures. Tip `dde507cc4594`: 1126 pass (the two GNUstep API
      tests), 269 unsupported, 16 expected failures, and one failure,
      `TestSBPlatform.test_get_reports_write_failure_remote`. That one is the
      machine: it passes 3 times in 10 at both the base and the tip, failing
      with `Failed to connect to 127.0.0.1:<port>` to the `lldb-server` it
      starts. So the series adds no API test failures. With the whole Shell
      suite at 0 failures, that's the evidence C and C++ users aren't
      affected.
- [x] **D8, first r8 fork run (2026-11-29, run 46311208917):** the cold
      build took 55½ minutes with ClangIR off (64 for r7), and the unit
      tests passed (227 + 32). **No lit test ran:** PR 4's explicit target
      list lacked `llvm-config`, which lit runs as it starts. Hiding every
      binary those targets don't build reproduced it locally, and showed
      that PR 29's test also needs `llvm-nm`. With both added, all 22 GNUstep
      tests and BuildScript pass with nothing else present. Fixed in PR 4;
      the tip is now `7bda2ba4c409`, which differs from `dde507cc4594` only
      in the workflow, so the per-commit and suite results above still
      hold. Backup tag: `backup/pr-series-r8-pre-citargets-20261129`.
      **Re-runs, green:** PR 4 alone on main (`ci/r8-pr4`), nothing cached:
      49½ minutes, `objc-gnustep-print.m` passes (run 46317424466). The tip,
      warm: about 6 minutes, 22/22 GNUstep tests, 224 + 32 unit tests and
      BuildScript pass (run 46317420347). **Guard check, red as it should
      be** (run 46322305808, `ci/r8-guard`, which drops
      `LLDB_TEST_OBJC_GNUSTEP_BASE_DIR`): the two tests that need
      gnustep-base report UNSUPPORTED, and the job fails with "GNUstep tests
      did not run; is the GNUstep prefix complete?". That run's cold build
      took 80 minutes against 55½ for the same tree hours earlier: runner
      variance, still inside the 120-minute timeout. The PR 4 draft and the
      RFC follow-up now quote cold runs of about 50 to 85 minutes.
- [x] **PR 7: stepping into a send to a corrupted receiver killed the
      inferior** (found by the hostile inferior, 2026-11-29). The step's
      `objc_msg_lookup` call faults on the bad receiver; LLDB unwinds it and
      gives up the step, but the call's SIGSEGV stays the thread's stop
      reason, and resuming the step hands it to the inferior. Now the plan
      restores the thread's state after a failed call, and the step stops at
      the fault, as `continue` does. PR 7's stepping test has a new case,
      which fails without the fix; PR 24 converts its RUN line like the
      others. Tip `53a4cd781772` (backup tag
      `backup/pr-series-r8-pre-stepin-20261129`); the fork CI passed all 22
      GNUstep tests there (run 46322182879), and the PR 7 guide explains the
      fix. Apple's trampoline plan has
      the same pattern, so it is likely an upstream bug too (untested; needs
      macOS).
- [x] **The dynamic tests** (2026-11-29 to 30; tools in `fuzz/`, results and
      findings in `drafts/security-audit-r3-response.md`). Against an ASan +
      UBSan build of the r8 tip, the GNUstep unit, Shell and API tests and
      the whole Shell suite pass (the suite's 2 failures are an ASan artifact
      and upstream D-9); the hostile inferior's 23 cases are clean; the three
      fuzzers ran 2 hours each (22 million inputs); 1000 mutated cores ran.
      One plugin bug: **D-6, fixed in PR 19.** An encoding with an array of
      millions of zero-sized records took clang minutes to lay out; the
      parser now refuses more than one, and a further hour of fuzzing found
      nothing. PRs 19–29 change only by that, and PR 19's message by one
      sentence; PR 19 alone and the tip build and pass their tests again
      (`verify_commits.sh`). Tip `da832c7b0505` (backup tag
      `backup/pr-series-r8-pre-zerosize-20261130`).
- [ ] **Decide: upstream bugs found by the dynamic tests** (details in the
      audit response). None is in the series, and no upstream issue exists
      for any of them:
      - D-5: an ASan build with `BUILD_SHARED_LIBS` doesn't link
        (`--exclude-libs,ALL`); a small CMake fix. Claude has no strong
        view: it only bites sanitized Linux builds.
      - D-7: a core or process whose `link_map` list loops hangs LLDB in
        the POSIX dynamic loader. Claude recommends this one: a fix (stop
        at a repeated entry) plus a test.
      - D-8: the statistics timers use the wall clock, so a clock step
        makes a negative duration (UB, and a bogus `statistics dump`
        time). A one-line fix (`steady_clock`).
      - D-9: a `memcpy` to a null buffer in `ValueObject.cpp` (UB, harmless).
        A one-line fix.
      - D-10: a bad `l_addr` in a core trips an assertion in
        `ObjectFilePlaceholder` (assertion builds only).
- [ ] **Decide: core files (D-3).** On a Linux core with the default
      `coredump_filter`, the plugin finds no classes, so no dynamic types or
      Foundation summaries: class names and type strings live in `.rodata`,
      which the kernel doesn't dump, and the plugin reads through the
      process. Reading strings through the target (as upstream's string
      formatters do) would fix it. Options: (a) fix it in the owning commits
      (5, 20 and the method-list reader); (b) a separate PR at the end;
      (c) document it as a limit. Claude recommends (b): it's a feature, not
      a regression, and it keeps the reviewed PRs as they are.
- [ ] The full validation matrix: Linux per commit, Windows MSVC and MinGW,
      macOS coverage, and the fork CI.
- [x] Refresh the drafts:
      - the DM, which adds libobjc2's 7-entry `SmallObjectClasses` indexed
        by a 3-bit tag;
      - the RFC follow-up, for r8, with placeholders for the r8 results;
      - the PR 2–8 descriptions and reviewer guides.
- [ ] The guides for PR 9 onwards, written as each PR comes up (PR 2–8
      are done).
