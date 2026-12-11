#!/bin/bash
# Build and test each given commit of llvm-project on its own, the way premerge
# builds a PR, and print one summary line per commit.
#
# Usage: verify_commits.sh <commit>...
#   e.g. verify_commits.sh $(git -C ../llvm-project rev-list --reverse upstream/main..gnustep/pr-series)
#
# PROJECT_ROOT  llvm-project checkout (default: ../llvm-project next to this repo)
# BUILD_DIR     configured LLDB build dir inside it (default: build)
# LOG_DIR       where full build logs go (default: BUILD_DIR/gnustep-verify)
# NINJA_ARGS    extra ninja arguments, e.g. "-j5 -l 15" on a shared machine
# NICE          niceness for the builds and tests (default: 0)
# LIT_ARGS      extra llvm-lit arguments, e.g. "-j 5"
# WERROR_BASE   the series' base, for the -Werror sweep (default: upstream/main;
#               set it when upstream/main has moved past the base)
#
# Checks out each commit (detached) in PROJECT_ROOT, so the working tree must be
# clean and nothing else may be using the build dir. Per commit: regenerate
# build.ninja (so the target list is that commit's), build lldb, lldb-test and
# whichever GNUstep unit-test targets exist there, run the -Werror sweep over the
# files the series touches, run those unit tests, and run every objc-gnustep
# Shell and API test. Build and lit logs go to LOG_DIR as build-<sha>.log and
# lit-<sha>.log.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="${PROJECT_ROOT:-$(dirname "$(dirname "$SCRIPT_DIR")")/llvm-project}"
BUILD_DIR="${BUILD_DIR:-build}"
cd "$PROJECT_ROOT" || exit 2
BUILD_DIR="$(realpath -- "$BUILD_DIR")" || exit 2
LOG_DIR="${LOG_DIR:-$BUILD_DIR/gnustep-verify}"
mkdir -p "$LOG_DIR" || exit 2
(( $# )) || { echo "pass at least one commit to verify" >&2; exit 2; }
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
  echo "working tree not clean; refusing to check out commits" >&2; exit 2
fi
failed=0
for c in "$@"; do
  if ! sha=$(git rev-parse --verify --short "$c^{commit}") ||
     ! git checkout -q --detach "$sha"; then
    echo "$c CHECKOUT FAILED"
    failed=1
    continue
  fi

  log="$LOG_DIR/build-$sha.log"
  if ! nice -n "${NICE:-0}" ninja -C "$BUILD_DIR" build.ninja > "$log" 2>&1 ||
     ! available=$(ninja -C "$BUILD_DIR" -t targets all 2>>"$log"); then
    echo "$sha CONFIGURATION FAILED ($log)"
    failed=1
    continue
  fi

  targets=(lldb lldb-test clang FileCheck count not split-file llvm-config
           llvm-nm llvm-objcopy llvm-strip)
  if grep -q '^lldb-server:' <<<"$available"; then
    targets+=(lldb-server)
  fi
  unit_bins=()
  for p in LanguageRuntime/ObjC/GNUstepObjCRuntime/LanguageRuntimeObjCGNUstepTests \
           Language/ObjC/LanguageObjCTests; do
    if grep -q "^${p##*/}:" <<<"$available"; then
      targets+=("${p##*/}")
      unit_bins+=("$BUILD_DIR/tools/lldb/unittests/$p")
    fi
  done

  # shellcheck disable=SC2086 # NINJA_ARGS is a list of flags.
  if ! nice -n "${NICE:-0}" ninja ${NINJA_ARGS:-} -C "$BUILD_DIR" "${targets[@]}" >> "$log" 2>&1; then
    echo "$sha BUILD FAILED ($log)"
    failed=1
    continue
  fi

  result=PASS
  if ! PROJECT_ROOT="$PWD" BUILD_DIR="$BUILD_DIR" nice -n "${NICE:-0}" \
       bash "$SCRIPT_DIR/werror_sweep.sh" "${WERROR_BASE:-upstream/main}" \
       > "$LOG_DIR/werror-$sha.log" 2>&1; then
    echo "$sha WARNING OR FORMAT SWEEP FAILED"
    result=FAIL
  fi
  for b in "${unit_bins[@]}"; do
    if ! nice -n "${NICE:-0}" "$b" > "$LOG_DIR/unit-$sha-${b##*/}.log" 2>&1; then
      echo "$sha ${b##*/} FAILED"
      result=FAIL
    fi
  done

  lit_log="$LOG_DIR/lit-$sha.log"
  # shellcheck disable=SC2086 # LIT_ARGS is a list of flags.
  if ! nice -n "${NICE:-0}" "$BUILD_DIR/bin/llvm-lit" -v ${LIT_ARGS:-} --filter=objc-gnustep \
       "$BUILD_DIR/tools/lldb/test/Shell" "$BUILD_DIR/tools/lldb/test/API" \
       > "$lit_log" 2>&1; then
    echo "$sha LIT FAILED"
    result=FAIL
  elif ! grep -q '^PASS: ' "$lit_log"; then
    echo "$sha NO GNUSTEP TEST PASSED"
    result=FAIL
  fi
  if grep -Eq '^(FAIL|UNRESOLVED|XPASS|TIMEOUT): ' "$lit_log"; then
    result=FAIL
  fi

  echo "$(git log -1 --format='%h %s') | $result | logs: $LOG_DIR"
  if [[ "$result" == FAIL ]]; then
    failed=1
  fi
done
exit "$failed"
